"""JSON API mirroring battles/views.py for the Next.js frontend — see accounts/api.py for
the overall JWT-API pattern. Live PvP itself stays on the WebSocket consumers
(battles/consumers.py); these endpoints cover the arena page and the AI-bot battle flow."""
import random

from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from accounts.models import Profile
from core.missions import advance_missions
from core.models import Notification
from core.reward_caps import claim_daily_reward
from tests_app.models import AnswerOption, Question
from tests_app.subject_utils import current_subject, resolve_subject
from .models import Battle, BattlePlayerAnswer, BattleRound

BOT_NAMES = ["Sardor", "Aziza", "Jahongir", "Malika", "Bekzod", "Nodira", "Farrux", "Kamola"]
ROUNDS_PER_BATTLE = 5
POINTS_PER_CORRECT = 10

# "Onlayn" — shu vaqt oralig'ida faol bo'lgan foydalanuvchi. accounts.models'dagi
# ensure_profile_for_user last_seen_at'ni har so'rovda (60s tezlikda) yangilaydi, ya'ni
# saytda ochiq turgan har bir foydalanuvchi shu oyna ichida qoladi.
ONLINE_WINDOW_MINUTES = 2


@api_view(['GET'])
def online_users_api(request):
    from accounts.models import Profile

    cutoff = timezone.now() - timezone.timedelta(minutes=ONLINE_WINDOW_MINUTES)
    profiles = (Profile.objects
                .filter(last_seen_at__gte=cutoff)
                .exclude(id=request.user.profile.id)
                .select_related('user')
                .order_by('-elo_rating')[:30])
    return Response({
        'users': [{
            'id': p.id,
            'name': p.user.first_name or p.user.username,
            'avatar': p.avatar_url or f'https://api.dicebear.com/7.x/adventurer/svg?seed={p.user.username}',
            'elo': p.elo_rating,
        } for p in profiles],
    })


@api_view(['GET'])
def arena_api(request):
    profile = request.user.profile
    finished_battles = Battle.objects.filter(Q(player1=profile) | Q(player2=profile), status='finished')
    total_battles = finished_battles.count()
    wins = finished_battles.filter(winner=profile).count()
    draws = finished_battles.filter(winner__isnull=True).count()
    losses = total_battles - wins - draws

    subject, subjects = resolve_subject(request)
    return Response({
        'total_battles': total_battles, 'wins': wins, 'losses': losses, 'draws': draws,
        'elo_rating': profile.elo_rating,
        'subjects': [{'id': s.id, 'name': s.name, 'slug': s.slug} for s in subjects],
        'selected_subject': subject.slug if subject else None,
    })


@api_view(['POST'])
def start_quiz_api(request):
    from django.db import transaction

    profile = request.user.profile
    subject = current_subject(request)

    raw_stake = request.data.get('stake_coins', 0) if isinstance(request.data, dict) else 0
    try:
        stake_coins = max(0, int(raw_stake or 0))
    except (TypeError, ValueError):
        stake_coins = 0
    if stake_coins not in (0, 25, 50, 100):
        return Response({'error': "Tikish miqdori faqat 0, 25, 50 yoki 100 tanga bo'lishi mumkin."}, status=400)

    rematch_id = request.data.get('rematch_battle_id') if isinstance(request.data, dict) else None
    rematch_battle = None
    if rematch_id:
        rematch_battle = Battle.objects.filter(pk=rematch_id, player1=profile).first()

    q_filter = Question.objects.filter(question_type__in=Question.SINGLE_ANSWER_TYPES, is_archived=False)
    if subject:
        q_filter = q_filter.filter(subject=subject)
    from intelligence.selection import arena_questions
    questions = arena_questions(q_filter.prefetch_related('choices'), ROUNDS_PER_BATTLE, [profile.elo_rating])
    if len(questions) < 2:
        return Response({'error': "Bu fanda jang uchun savollar yetarli emas."}, status=400)

    if stake_coins > 0:
        try:
            profile.add_coins(-stake_coins)
        except ValueError:
            return Response(
                {'error': f"Tikish uchun {stake_coins} ta Ildiz tangasi kerak. Balansingiz: {profile.coins} tanga."},
                status=400,
            )

    bot_name = rematch_battle.bot_name if (rematch_battle and rematch_battle.bot_name) else random.choice(BOT_NAMES)
    elo_offset = random.randint(-80, 80)
    bot_elo = (
        rematch_battle.bot_elo_rating
        if (rematch_battle and rematch_battle.bot_elo_rating)
        else max(500, profile.elo_rating + elo_offset)
    )
    bot_accuracy = min(0.92, max(0.35, 0.6 + (bot_elo - profile.elo_rating) / 400))

    battle = Battle.objects.create(
        player1=profile, status='active', is_vs_bot=True, bot_name=bot_name,
        bot_avatar_url=f'https://api.dicebear.com/7.x/adventurer/svg?seed={bot_name}',
        bot_elo_rating=bot_elo,
        stake_coins=stake_coins,
        rematch_of=rematch_battle,
    )

    questions_payload = []
    for idx, q in enumerate(questions, start=1):
        choices = list(q.choices.all())
        random.shuffle(choices)
        correct_choice = next((c for c in choices if c.is_correct), None)
        if correct_choice and random.random() < bot_accuracy:
            bot_choice, bot_is_correct = correct_choice, True
        else:
            wrong_choices = [c for c in choices if not c.is_correct]
            bot_choice = random.choice(wrong_choices) if wrong_choices else correct_choice
            bot_is_correct = bool(correct_choice and bot_choice.id == correct_choice.id)

        BattleRound.objects.create(battle=battle, question=q, round_number=idx, bot_choice=bot_choice, bot_is_correct=bot_is_correct)
        questions_payload.append({
            'round_number': idx, 'question_id': q.id, 'text': q.body,
            'choices': [{'id': c.id, 'text': c.text} for c in choices],
        })

    return Response({
        'battle_id': battle.id,
        'questions': questions_payload,
        'opponent': {'name': battle.bot_name, 'avatar': battle.bot_avatar_url, 'elo': battle.bot_elo_rating},
        'stake_coins': stake_coins,
        'pot_coins': stake_coins * 2,
        'is_rematch': bool(rematch_battle),
        'remaining_coins': profile.coins,
    })


@api_view(['POST'])
def submit_round_api(request):
    profile = request.user.profile
    battle_id = request.data.get('battle_id')
    round_number = request.data.get('round_number')
    choice_id = request.data.get('choice_id')

    battle = get_object_or_404(Battle, id=battle_id, player1=profile)
    if battle.status != 'active':
        return Response({'error': 'Bu jang faol emas.'}, status=400)

    battle_round = get_object_or_404(BattleRound, battle=battle, round_number=round_number)
    if BattlePlayerAnswer.objects.filter(battle_round=battle_round, player=profile).exists():
        return Response({'error': 'Bu raundga allaqachon javob berilgan.'}, status=400)

    selected_choice, is_correct = None, False
    if choice_id:
        selected_choice = get_object_or_404(AnswerOption, id=choice_id, question=battle_round.question)
        is_correct = selected_choice.is_correct

    BattlePlayerAnswer.objects.create(battle_round=battle_round, player=profile, selected_choice=selected_choice, is_correct=is_correct)

    correct_choice = battle_round.question.choices.filter(is_correct=True).first()
    player_score = BattlePlayerAnswer.objects.filter(battle_round__battle=battle, player=profile, is_correct=True).count() * POINTS_PER_CORRECT
    opponent_score = BattleRound.objects.filter(battle=battle, round_number__lte=battle_round.round_number, bot_is_correct=True).count() * POINTS_PER_CORRECT

    return Response({
        'is_correct': is_correct, 'correct_choice_id': correct_choice.id if correct_choice else None,
        'opponent_choice_id': battle_round.bot_choice_id, 'opponent_is_correct': battle_round.bot_is_correct,
        'player_score': player_score, 'opponent_score': opponent_score,
    })


@api_view(['POST'])
def finish_battle_api(request):
    profile = request.user.profile
    battle_id = request.data.get('battle_id')
    battle = get_object_or_404(Battle, id=battle_id, player1=profile)

    if battle.status == 'finished':
        return Response({'error': 'Bu jang allaqachon yakunlangan.'}, status=400)

    total_rounds = battle.rounds.count()
    answered_rounds = BattlePlayerAnswer.objects.filter(battle_round__battle=battle, player=profile).count()
    if answered_rounds < total_rounds:
        return Response({'error': 'Barcha raundlarga javob berilmagan.'}, status=400)

    player_score = BattlePlayerAnswer.objects.filter(battle_round__battle=battle, player=profile, is_correct=True).count() * POINTS_PER_CORRECT
    opponent_score = battle.rounds.filter(bot_is_correct=True).count() * POINTS_PER_CORRECT

    if player_score > opponent_score:
        result = 'win'
        battle.winner = profile
        xp_gained, coins_gained, elo_change = 200, 20, 25
    elif player_score < opponent_score:
        result = 'loss'
        xp_gained, coins_gained, elo_change = 20, 0, -15
    else:
        result = 'draw'
        xp_gained, coins_gained, elo_change = 50, 5, 0

    # Atomik "egallash": ikki parallel finish so'rovi mukofotni ikki marta bermasin.
    if not Battle.objects.filter(pk=battle.pk).exclude(status='finished').update(
            status='finished', finished_at=timezone.now()):
        return Response({'error': 'Bu jang allaqachon yakunlangan.'}, status=400)
    battle.status = 'finished'
    battle.finished_at = timezone.now()
    battle.save()

    # Bot bilan jang cheksiz boshlanadi — kunlik limitdan keyin XP/tanga berilmaydi
    # (ELO baribir o'zgaradi).
    if not claim_daily_reward(profile.id, 'battle_bot'):
        xp_gained, coins_gained = 0, 0

    # Stavka (Tikish) hisob-kitobi: g'olib 2x oladi, durangda tikilgan tanga qaytadi
    stake = battle.stake_coins or 0
    stake_payout = 0
    if stake > 0:
        if result == 'win':
            stake_payout = stake * 2
        elif result == 'draw':
            stake_payout = stake

    total_coins_awarded = coins_gained + stake_payout
    profile.add_xp(xp_gained)
    if total_coins_awarded > 0:
        profile.add_coins(total_coins_awarded)
    if result == 'win':
        profile.refresh_dtm_estimate()

    # ELO atomik: to'liq profile.save() boshqa so'rov yozgan tanga/XP'ni eski qiymat
    # bilan ustidan yozib yuborishi mumkin edi (lost update).
    from django.db.models import Value
    from django.db.models.functions import Greatest
    Profile.objects.filter(pk=profile.pk).update(
        elo_rating=Greatest(Value(500), F('elo_rating') + elo_change))
    profile.refresh_from_db(fields=['elo_rating', 'coins', 'estimated_dtm_score'])

    # Vazifa "1 ta jangda QATNASHISH" deydi, shuning uchun natijadan qat'i nazar
    # hisoblanadi. Ilgari faqat g'alaba sanalardi va yutqazgan o'quvchi jang qilsa ham
    # vazifasi 0/1 bo'lib qolaverardi.
    advance_missions(profile, 'battle')

    stake_note = f" (Tikish mukofoti: +{stake_payout} 🪙!)" if stake_payout > stake else (
        f" (Tikilgan {stake} 🪙 qaytarildi)" if stake_payout == stake and stake > 0 else (
            f" (-{stake} 🪙 tikish boy berildi)" if stake > 0 else ""
        )
    )
    result_messages = {
        'win': ("Battle g'olibi!", f"Arena jangida g'olib bo'ldingiz! +{xp_gained} XP, +{total_coins_awarded} tanga, +{elo_change} ELO balli berildi!{stake_note}"),
        'loss': ("Battle yakunlandi", f"Arena jangida yutqazdingiz. ELO reytingingiz: {elo_change} balli o'zgardi.{stake_note}"),
        'draw': ("Battle durang!", f"Jang durang bilan yakunlandi. +{xp_gained} XP, +{coins_gained} tanga berildi.{stake_note}"),
    }
    title, message = result_messages[result]
    Notification.objects.create(profile=profile, title=title, message=message, type='battle')

    return Response({
        'result': result,
        'player_score': player_score,
        'opponent_score': opponent_score,
        'xp_gained': xp_gained,
        'coins_gained': total_coins_awarded,
        'stake_coins': stake,
        'stake_payout': stake_payout,
        'elo_change': elo_change,
        'msg': message,
        'can_rematch': True,
        'rematch_cta': "Yana bir marta kuch sinashamizmi? (Revansh)",
        'battle_id': battle.id,
        'remaining_coins': profile.coins,
    })
