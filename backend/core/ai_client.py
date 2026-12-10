"""Thin client for AI chat-completions with a two-provider chain.

Used by the AI Mentor chat (learning app), the post-test AI feedback and the
revision-mistake explanations (tests_app). Provider chain:

    1. Groq Cloud (OpenAI-compatible) — settings.GROQ_API_KEY bo'lsa;
    2. Lokal Ollama zaxira — settings.OLLAMA_API_URL bo'lsa (Groq ishlamay
       qolganda, masalan kunlik token limiti tugaganda, AI funksiyalari
       o'chib qolmasligi uchun).

Callers must treat a None return as "AI unavailable" and fall back to their
own rule-based logic — this keeps every AI feature working even with no
provider configured at all.
"""
import json
import logging
import re

import requests
import time
from django.conf import settings

from . import ai_models

logger = logging.getLogger(__name__)

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

# Mulohaza modellari (qwen3 va shu kabilar) javobni <think>...</think> bloki bilan
# boshlaydi. Bu blok foydalanuvchiga ko'rsatilmasligi kerak: u ichki qoralama, ko'pincha
# javobning o'zidan uzunroq va boshqa tilda.
_THINK_OPEN, _THINK_CLOSE = '<think>', '</think>'


def _strip_think(text):
    return re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()


def _strip_think_stream(chunks):
    """Oqim uchun: teglar bo'laklarga bo'linib kelishi mumkin, shuning uchun holatni
    saqlaymiz va yopilmagan teg ehtimoli bo'lgan dumni bufer'da ushlab turamiz."""
    buf, inside, first = '', False, True
    tail = max(len(_THINK_OPEN), len(_THINK_CLOSE)) - 1
    for chunk in chunks:
        buf += chunk
        while True:
            if inside:
                end = buf.find(_THINK_CLOSE)
                if end == -1:
                    buf = buf[-tail:] if len(buf) > tail else buf
                    break
                buf = buf[end + len(_THINK_CLOSE):]
                inside = False
                continue
            start = buf.find(_THINK_OPEN)
            if start != -1:
                out, buf, inside = buf[:start], buf[start + len(_THINK_OPEN):], True
                if out.strip():
                    yield out.lstrip() if first else out
                    first = False
                continue
            safe = len(buf) - tail
            if safe > 0:
                out, buf = buf[:safe], buf[safe:]
                if first:
                    out = out.lstrip()
                    if not out:
                        break
                    first = False
                yield out
            break
    if not inside and buf.strip():
        yield buf.lstrip() if first else buf

# --- Circuit breaker -----------------------------------------------------------
# When the provider is unreachable at the network level (DNS, proxy, firewall) every
# call pays the full timeout before failing. That turned a blocked host into
# ~20s of dead wait per request — and with the Ollama fallback behind it, up to 80s —
# on pages that grade answers or run the mentor chat.
#
# So the first connection-level failure "opens the circuit": for the next
# BREAKER_COOLDOWN seconds we skip the call entirely and return None immediately, which
# drops callers straight onto their rule-based fallback. HTTP errors (401, 429, 500) do
# NOT open it — those mean the host is reachable and the request itself was the problem.
BREAKER_COOLDOWN = 300  # 5 minutes
_BREAKER_KEY = 'ai_client:down:{provider}'


def _is_down(provider):
    from django.core.cache import cache
    return cache.get(_BREAKER_KEY.format(provider=provider)) is not None


def _mark_down(provider, exc):
    from django.core.cache import cache
    cache.set(_BREAKER_KEY.format(provider=provider), '1', BREAKER_COOLDOWN)
    logger.warning("%s unreachable (%s) — skipping it for %ss",
                   provider, type(exc).__name__, BREAKER_COOLDOWN)


# Network-level failures: the host could not be reached at all.
_UNREACHABLE = (
    requests.exceptions.ConnectionError,   # covers ProxyError and DNS failures
    requests.exceptions.Timeout,
)

# (connect, read): a blocked proxy or dead host is rejected in seconds instead of
# burning the whole read-timeout window meant for slow-but-working responses.
CONNECT_TIMEOUT = 3


def _log_ai_usage(provider, model_name, endpoint, prompt_tokens, completion_tokens, total_tokens, cost, response_time_ms, success, error_message='', first_token_ms=None):
    try:
        from panel.models import AIUsageLog
        AIUsageLog.objects.create(
            provider=provider,
            model_name=model_name or '',
            endpoint=endpoint,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=cost,
            response_time_ms=response_time_ms,
            success=success,
            error_message=error_message,
            first_token_ms=first_token_ms,
        )
    except Exception as e:
        logger.debug("Failed to record AIUsageLog: %s", e)


# Model names and task routing live in core.ai_models (kept as aliases for old imports).
_DEPRECATED_GROQ_MODELS = ai_models.DEPRECATED_GROQ_MODELS
DEFAULT_GROQ_FALLBACKS = ai_models.DEFAULT_GROQ_FALLBACKS

# Groq "bunday model yo'q" deb javob bergan model shu muddatga eslab qolinadi. Aks holda
# `.env` dagi noto'g'ri GROQ_MODEL har bir so'rovda avval 404 olib, keyin zaxiraga
# o'tardi — ikki baravar kechikish va ikki baravar so'rov (zaxira modelning rate
# limitini ham tezroq tugatadi, prod loglarida aynan 404 dan keyin 429 ko'rinardi).
DEAD_MODEL_TTL = 6 * 60 * 60  # 6 soat
_DEAD_MODEL_KEY = 'ai_client:groq_dead_model:{model}'


def _mark_model_dead(model, status, body):
    from django.core.cache import cache
    cache.set(_DEAD_MODEL_KEY.format(model=model), '1', DEAD_MODEL_TTL)
    logger.error(
        "Groq modeli '%s' mavjud emas (%s) — %s soat davomida zaxira modellar ishlatiladi. "
        "backend/.env dagi GROQ_MODEL ni tuzating. Javob: %s",
        model, status, DEAD_MODEL_TTL // 3600, body,
    )


def _is_model_dead(model):
    from django.core.cache import cache
    return cache.get(_DEAD_MODEL_KEY.format(model=model)) is not None


def _is_model_missing(status, body):
    """404 model_not_found yoki 400 model_decommissioned — model nomi muammosi,
    kalit yoki so'rov emas. Faqat shu holda keyingi modelga o'tish ma'noli."""
    if status == 404:
        return True
    return status == 400 and ('model_decommissioned' in body or 'model_not_found' in body)


def _groq_model_candidates(task=None):
    """Sinash tartibi: vazifa modeli, GROQ_MODEL, keyin GROQ_FALLBACK_MODELS; takrorlar va
    o'lik deb belgilanganlar tashlab yuboriladi. Hammasi o'lik bo'lsa ham bo'sh ro'yxat
    qaytarmaymiz — kesh muddati tugashini kutmasdan oxirgisini sinab ko'ramiz."""
    ordered = ai_models.text_chain(task)
    alive = [m for m in ordered if not _is_model_dead(m)]
    return alive or ordered[-1:]


def _is_json_validate_failed(status, body):
    """Groq JSON rejimida model javobi JSON validatsiyasidan o'tmadi. Bu so'rov yoki
    model nomi xatosi emas — model tasodifan buzuq JSON yozgan (masalan, satr ichida
    qochirilmagan qo'shtirnoq yoki xom yangi qator). Boshqa model yoki qayta urinish
    odatda yordam beradi."""
    return status == 400 and 'json_validate_failed' in body


def _parse_json_lenient(text):
    """Buzuq JSON'ni tiklashga urinish: kod bloklarini olib tashlaydi, birinchi `{` va
    oxirgi `}` orasini oladi, satr ichidagi xom yangi qatorlarga ruxsat beradi
    (`strict=False`). Muvaffaqiyatli bo'lsa toza JSON matnini, aks holda None qaytaradi."""
    if not isinstance(text, str):
        return None
    s = text.strip()
    if s.startswith('```'):
        s = s.strip('`')
        if s.lower().startswith('json'):
            s = s[4:]
    start, end = s.find('{'), s.rfind('}')
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(s[start:end + 1], strict=False)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    return json.dumps(data, ensure_ascii=False)


def _recover_failed_generation(exc):
    """`json_validate_failed` javobidagi `failed_generation` dan JSON'ni tiklaydi."""
    try:
        err = (exc.response.json() or {}).get('error') or {}
    except Exception:
        return None
    return _parse_json_lenient(err.get('failed_generation'))


def _http_error_details(exc):
    status = exc.response.status_code if exc.response is not None else None
    body = (exc.response.text or '')[:300] if exc.response is not None else ''
    return status, body


def _ask_groq(messages, temperature, response_format, timeout, on_error=None, model=None, task=None,
              endpoint='ask_groq'):
    api_key = settings.GROQ_API_KEY
    if not api_key or _is_down('groq'):
        return None

    last_status, last_body = None, ''
    # An explicit model is tried alone: falling back to the shared models would spend their quota.
    for model_name in ([model] if model else _groq_model_candidates(task)):
        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = response_format

        t0 = time.time()
        try:
            resp = requests.post(
                GROQ_API_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
                timeout=(CONNECT_TIMEOUT, timeout),
            )
            elapsed_ms = int((time.time() - t0) * 1000)
            resp.raise_for_status()
            resp_json = resp.json()
            usage = resp_json.get("usage", {})
            prompt_t = usage.get("prompt_tokens", 0)
            comp_t = usage.get("completion_tokens", 0)
            total_t = usage.get("total_tokens", prompt_t + comp_t)
            cost = ai_models.cost_usd(model_name, prompt_t, comp_t)
            _log_ai_usage(
                provider='groq',
                model_name=model_name,
                endpoint=endpoint,
                prompt_tokens=prompt_t,
                completion_tokens=comp_t,
                total_tokens=total_t,
                cost=cost,
                response_time_ms=elapsed_ms,
                success=True,
            )
            return _strip_think(resp_json["choices"][0]["message"]["content"])
        except _UNREACHABLE as exc:
            elapsed_ms = int((time.time() - t0) * 1000)
            _log_ai_usage('groq', model_name, endpoint, 0, 0, 0, 0, elapsed_ms, False, str(exc))
            _mark_down('groq', exc)
            return None
        except requests.exceptions.HTTPError as exc:
            elapsed_ms = int((time.time() - t0) * 1000)
            status, body = _http_error_details(exc)
            _log_ai_usage('groq', model_name, endpoint, 0, 0, 0, 0, elapsed_ms, False, f"{status}: {body}")
            last_status, last_body = status, body
            if _is_model_missing(status, body):
                # Model nomi xato — eslab qolamiz va keyingi modelni sinaymiz.
                _mark_model_dead(model_name, status, body)
                continue
            if _is_json_validate_failed(status, body):
                # Model JSON'ni buzib yozdi. Avval Groq qaytargan `failed_generation`
                # ni tiklashga urinamiz; bo'lmasa keyingi modelni sinaymiz. Model o'lik
                # deb belgilanmaydi — bu tasodifiy xato, model ishlayapti.
                recovered = _recover_failed_generation(exc)
                if recovered is not None:
                    logger.info("Groq json_validate_failed (%s): failed_generation tiklandi", model_name)
                    return recovered
                logger.warning("Groq json_validate_failed (%s) — keyingi model sinaladi", model_name)
                continue
            # 401/429/5xx — model emas, kalit/limit/server muammosi: boshqa model ham
            # yordam bermaydi, darhol Ollama/qoida-asosli fallback'ga o'tamiz.
            logger.error("Groq API %s (%s): %s", status, model_name, body)
            break
        except Exception as exc:
            elapsed_ms = int((time.time() - t0) * 1000)
            _log_ai_usage('groq', model_name, endpoint, 0, 0, 0, 0, elapsed_ms, False, str(exc))
            logger.exception("Groq API call failed")
            return None

    if on_error and last_status is not None:
        on_error('groq', last_status, last_body)
    return None


def _ask_ollama(messages, temperature, response_format, timeout, on_error=None):
    base_url = (settings.OLLAMA_API_URL or "").rstrip("/")
    if not base_url or _is_down('ollama'):
        return None

    payload = {
        "model": settings.OLLAMA_AI_MODEL,
        "messages": messages,
        "stream": False,
        # think=False — qwen3'ning ichki mulohaza rejimini o'chiradi (3x tezroq)
        "think": False,
        "options": {"temperature": temperature},
    }
    if response_format and response_format.get("type") == "json_object":
        payload["format"] = "json"

    try:
        resp = requests.post(f"{base_url}/api/chat", json=payload,
                             timeout=(CONNECT_TIMEOUT, max(timeout, 60)))
        resp.raise_for_status()
        content = resp.json()["message"]["content"]
        # Ba'zi modellar think=False'ni bilmaydi — <think> bloklarini tozalaymiz
        return _strip_think(content)
    except _UNREACHABLE as exc:
        _mark_down('ollama', exc)
        return None
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        body = (exc.response.text or '')[:300] if exc.response is not None else ''
        logger.error("Ollama API %s: %s", status, body)
        if on_error:
            on_error('ollama', status, body)
        return None
    except Exception:
        logger.exception("Ollama API call failed")
        return None


def ask_groq(messages, temperature=0.6, response_format=None, timeout=10.0, on_error=None, model=None,
             task=None, endpoint='ask_groq'):
    """Public entry point (nomi tarixiy — endi provider zanjiri).

    Avval Groq, u ishlamasa lokal Ollama. Ikkalasi ham bo'lmasa None —
    chaqiruvchi o'zining qoida-asosli fallback'iga o'tadi.

    `on_error(provider, status_code, body)` — optional — is called for every HTTP-level
    failure (both providers), so a caller that needs to tell "rate limited" apart from
    "misconfigured/unreachable" can, without changing the None-on-failure contract every
    existing caller already relies on.
    """
    content = _ask_groq(messages, temperature, response_format, timeout, on_error=on_error, model=model,
                        task=task, endpoint=endpoint)
    if content is None:
        content = _ask_ollama(messages, temperature, response_format, timeout, on_error=on_error)
    return content


def ask_groq_json(messages, temperature=0.3, timeout=10.0, fallback_json=None, model=None):
    """Circuit Breaker bilan himoyalangan xavfsiz JSON AI so'rovi.
    Provayder ishlamay qolsa yoki xato bo'lsa, hech qachon 500 bermaydi — zaxira fallback_json qaytaradi.
    """
    try:
        raw = ask_groq(
            messages,
            temperature=temperature,
            response_format={"type": "json_object"},
            timeout=timeout,
            model=model,
        )
        if raw:
            return json.loads(raw)
    except Exception as exc:
        logger.warning("ask_groq_json fallback triggered: %s", exc)

    return fallback_json if fallback_json is not None else {}


def ask_groq_stream(messages, temperature=0.6, timeout=10.0, stream_status=None, task='chat'):
    """Streaming variant for the AI Mentor chat — yields text deltas as Groq produces
    them, instead of waiting for the whole reply (the AI Mentor feels noticeably
    slower without this, since a 3-6 sentence answer can take several seconds).

    Deliberately Groq-only, no Ollama fallback here: the caller (learning.views) checks
    whether anything was actually yielded and falls back to the existing ask_groq/Ollama/
    rule-based chain (build_mentor_reply) as one complete chunk when this yields nothing —
    same reliability as before, streaming is purely an enhancement on the happy path.

    `stream_status` (optional dict) receives: complete (saw [DONE]), model, usage (when the
    provider reports it in a chunk) and error ('unreachable' or the HTTP status).
    """
    status = stream_status if stream_status is not None else {}
    def _deltas():
        api_key = settings.GROQ_API_KEY
        if not api_key or _is_down('groq'):
            status['error'] = 'unavailable'
            return

        for model_name in _groq_model_candidates(task):
            status['model'] = model_name
            payload = {
                "model": model_name,
                "messages": messages,
                "temperature": temperature,
                "stream": True,
            }
            try:
                with requests.post(
                    GROQ_API_URL,
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=payload,
                    timeout=(CONNECT_TIMEOUT, timeout),
                    stream=True,
                ) as resp:
                    # raise_for_status hech narsa yield qilinmasdan oldin ishlaydi —
                    # shuning uchun 404 da keyingi modelga xavfsiz o'tish mumkin.
                    resp.raise_for_status()
                    # Groq oqimni `text/event-stream` deb yuboradi va sarlavhada charset
                    # ko'rsatmaydi. Bunday holda `requests` RFC 2616 bo'yicha latin-1 ga
                    # tushadi, shuning uchun `decode_unicode=True` o'zbekcha `oʻ`, `gʻ` va
                    # tirelarni `OÊ»`, `â€"` kabi axlatga aylantiradi.
                    resp.encoding = 'utf-8'
                    for line in resp.iter_lines(decode_unicode=True):
                        if not line or not line.startswith("data: "):
                            continue
                        data = line[len("data: "):]
                        if data.strip() == "[DONE]":
                            # Lets a caller tell a finished answer from one cut off mid-stream.
                            status["complete"] = True
                            break
                        try:
                            obj = json.loads(data)
                        except ValueError:
                            continue
                        # Groq reports token usage on the last chunk (x_groq.usage); OpenAI-style 'usage' too.
                        usage = (obj.get('x_groq') or {}).get('usage') or obj.get('usage')
                        if usage:
                            status['usage'] = usage
                        try:
                            delta = obj["choices"][0]["delta"].get("content")
                        except (KeyError, IndexError, TypeError):
                            continue
                        if delta:
                            yield delta
                return
            except _UNREACHABLE as exc:
                _mark_down('groq', exc)
                status['error'] = 'unreachable'
                return
            except requests.exceptions.HTTPError as exc:
                code, body = _http_error_details(exc)
                if _is_model_missing(code, body):
                    _mark_model_dead(model_name, code, body)
                    continue
                status['error'] = code
                logger.error("Groq streaming API %s (%s): %s", code, model_name, body)
                return
            except Exception:
                status['error'] = 'exception'
                logger.exception("Groq streaming call failed")
                return

    yield from _strip_think_stream(_deltas())


GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


def transcribe_audio(data, filename, content_type, language='uz', timeout=30.0):
    """Speech -> text with the configured STT model (settings.GROQ_STT_MODEL). None when not
    configured or on any failure; callers show "not available" instead of guessing."""
    models = ai_models.task_models('stt')
    if not settings.GROQ_API_KEY or not models or _is_down('groq'):
        return None
    t0 = time.time()
    try:
        resp = requests.post(GROQ_STT_URL, headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
                             data={'model': models[0], 'language': language, 'response_format': 'json'},
                             files={'file': (filename, data, content_type)}, timeout=(CONNECT_TIMEOUT, timeout))
        resp.raise_for_status()
        text = (resp.json().get('text') or '').strip()
        _log_ai_usage('groq', models[0], 'tutor_stt', 0, 0, 0, 0, int((time.time() - t0) * 1000), True)
        return text or None
    except _UNREACHABLE as exc:
        _mark_down('groq', exc)
    except requests.exceptions.HTTPError as exc:
        status, body = _http_error_details(exc)
        logger.error("Groq STT %s (%s): %s", status, models[0], body)
    except Exception:
        logger.exception("Groq STT call failed")
    _log_ai_usage('groq', models[0], 'tutor_stt', 0, 0, 0, 0, int((time.time() - t0) * 1000), False, 'stt failed')
    return None
