"""Shop domain logic — kept out of views so it can be reused by the bot, management
commands and future APIs, and unit-tested without HTTP.

Money-safety: every coin mutation happens inside a single `transaction.atomic()` with
`select_for_update()` on the buyer's Profile row, so two concurrent purchases can never
both read the old balance and double-spend. This is the piece that must stay correct at
10k users, where concurrent requests from the same account are a real race.
"""
from django.core.cache import cache
from django.db import transaction

from accounts.models import Profile

from .models import InventoryItem, Purchase, ShopItem, StreakFreezeLog

STREAK_FREEZE_SLUG = 'streak_freeze'
PREMIUM_TEST_UNLOCK_SLUG = 'premium_test_unlock'

EQUIPPED_CACHE_KEY = 'shop:equipped:{pid}'
# Qisqa TTL ataylab: kesh `equip_item()` da tozalanadi, lekin LocMemCache HAR BIR
# jarayonda alohida (settings.CACHES: Redis faqat REDIS_URL bo'lsa). Ya'ni bir ishchi
# jarayonda taqilgan bezak boshqasida hali eski holatda ko'rinishi mumkin. 30 daqiqada
# bu "sotib oldim, lekin o'zgarmadi" degan taassurot beradi; 2 daqiqa esa yuklamani
# ham kamaytiradi, ham noto'g'ri holat uzoq turmasligini kafolatlaydi.
EQUIPPED_CACHE_TTL = 120


class ShopError(Exception):
    """Expected, user-facing purchase/equip failure carrying a safe message."""


@transaction.atomic
def purchase_item(profile, item):
    """Buy one unit of `item` for `profile`. Returns (locked_profile, inventory_item).
    Raises ShopError on any business-rule failure (already handled by callers)."""
    locked = Profile.objects.select_for_update().get(pk=profile.pk)

    if not item.is_active or item.slug == PREMIUM_TEST_UNLOCK_SLUG:
        # Premium mock — pullik mahsulot (Premium/PRO): tangaga sotilmaydi. Ilgari bu yerdan
        # 450 tangaga barcha premium mocklar ochilardi. Avval sotib olganlarga tegilmaydi.
        raise ShopError("Bu mahsulot hozir mavjud emas.")
    if item.required_level and locked.level < item.required_level:
        raise ShopError(f"Bu mahsulot {item.required_level}-darajadan ochiladi.")

    inv = InventoryItem.objects.select_for_update().filter(profile=locked, item=item).first()
    if inv and not item.is_consumable:
        raise ShopError("Bu mahsulot sizda allaqachon bor.")
    if item.slug == PREMIUM_TEST_UNLOCK_SLUG and (locked.premium_mock_test_unlocked or inv is not None):
        # Already unlocked some other way (a real-money Payment or prior shop buy) —
        # strictly one-time purchase.
        raise ShopError("Premium testlar sizda allaqachon ochiq (bir martalik xarid).")
    if locked.coins < item.price_coins or item.price_coins < 0:
        raise ShopError("Tangangiz yetarli emas.")

    from django.db.models import F
    updated_rows = Profile.objects.filter(pk=locked.pk, coins__gte=item.price_coins).update(
        coins=F('coins') - item.price_coins
    )
    if updated_rows == 0:
        raise ShopError("Tangangiz yetarli emas yoki balans o'zgargan.")

    locked.refresh_from_db(fields=['coins'])
    if item.slug == PREMIUM_TEST_UNLOCK_SLUG:
        locked.premium_mock_test_unlocked = True
        locked.save(update_fields=['premium_mock_test_unlocked'])

    if inv:  # consumable restock
        inv.quantity += 1
        inv.save(update_fields=['quantity', 'updated_at'])
    else:
        # Bezak xarid qilinganda darhol avtomatik taqilsin
        should_equip = item.is_equippable
        if should_equip:
            InventoryItem.objects.filter(
                profile=locked, item__category=item.category, is_equipped=True
            ).update(is_equipped=False)
        inv = InventoryItem.objects.create(profile=locked, item=item, quantity=1, is_equipped=should_equip)
        if should_equip:
            _bust_equipped_cache(locked.pk)

    Purchase.objects.create(
        profile=locked, item=item, item_name=item.name,
        coins_spent=item.price_coins, quantity=1,
    )
    return locked, inv


@transaction.atomic
def equip_item(profile, item):
    """Equip a cosmetic, unequipping whatever else is active in the same category."""
    inv = InventoryItem.objects.select_for_update().filter(profile=profile, item=item).first()
    if not inv:
        raise ShopError("Bu mahsulot sizda yo'q.")
    if not item.is_equippable:
        raise ShopError("Bu mahsulotni faollashtirib bo'lmaydi.")

    (InventoryItem.objects
     .filter(profile=profile, item__category=item.category, is_equipped=True)
     .exclude(pk=inv.pk)
     .update(is_equipped=False))
    inv.is_equipped = True
    inv.save(update_fields=['is_equipped', 'updated_at'])
    _bust_equipped_cache(profile.pk)
    return inv


@transaction.atomic
def unequip_item(profile, item):
    InventoryItem.objects.filter(profile=profile, item=item, is_equipped=True).update(is_equipped=False)
    _bust_equipped_cache(profile.pk)


def get_equipped(profile):
    """Return {category: {slug, name, icon_name, rarity, payload}} for the profile's
    currently-equipped cosmetics. Cached per profile so the context processor that runs
    on every page render is a single cache hit, not a DB query."""
    key = EQUIPPED_CACHE_KEY.format(pid=profile.pk)
    try:
        data = cache.get(key)
    except Exception:
        data = None
    if data is None:
        data = {}
        qs = (InventoryItem.objects
              .filter(profile=profile, is_equipped=True,
                      item__category__in=ShopItem.EQUIPPABLE_CATEGORIES)
              .select_related('item'))
        for inv in qs:
            data[inv.item.category] = {
                'slug': inv.item.slug,
                'name': inv.item.name,
                'icon_name': inv.item.icon_name,
                'rarity': inv.item.rarity,
                'payload': inv.item.payload,
            }
        try:
            cache.set(key, data, EQUIPPED_CACHE_TTL)
        except Exception:
            pass
    return data


def get_equipped_bulk(profile_ids):
    """{profile_id: {category: {...}}} — bir nechta profil uchun BITTA so'rovda.

    Reyting jadvalida 15-25 ta qator bo'ladi; har biri uchun `get_equipped()` chaqirish
    o'sha qadar alohida so'rov degani. Bu yerda hammasi bitta `profile_id__in` so'rovi
    bilan olinadi."""
    result = {pid: {} for pid in profile_ids}
    if not profile_ids:
        return result

    qs = (InventoryItem.objects
          .filter(profile_id__in=profile_ids, is_equipped=True,
                  item__category__in=ShopItem.EQUIPPABLE_CATEGORIES)
          .select_related('item'))
    for inv in qs:
        result[inv.profile_id][inv.item.category] = {
            'slug': inv.item.slug,
            'name': inv.item.name,
            'icon_name': inv.item.icon_name,
            'rarity': inv.item.rarity,
            'payload': inv.item.payload,
        }
    return result


def display_avatar_url(profile_avatar_url, cosmetics):
    """Ekranda ko'rinadigan avatar: taqilgan avatar kosmetikasi ustun."""
    payload = (cosmetics or {}).get('avatar', {}).get('payload') or {}
    return payload.get('avatar_url') or profile_avatar_url


def _bust_equipped_cache(profile_pk):
    try:
        cache.delete(EQUIPPED_CACHE_KEY.format(pid=profile_pk))
    except Exception:
        pass


# --- Streak Freeze (Feature 6) -------------------------------------------------

def available_freezes(profile):
    """How many Streak-Freeze units this profile currently holds (0 if none/unowned)."""
    item = ShopItem.objects.filter(slug=STREAK_FREEZE_SLUG).first()
    if not item:
        return 0
    inv = InventoryItem.objects.filter(profile=profile, item=item).first()
    return inv.quantity if inv else 0


@transaction.atomic
def consume_freezes(profile, needed, streak_before=0):
    """Spend exactly `needed` Streak-Freeze units to bridge a `needed`-day activity gap —
    but only if the profile owns at least that many (a freeze that can't fully save the
    streak is never wasted). Returns the number consumed (0 or `needed`). Row-locked so
    two concurrent streak updates can't double-spend."""
    if needed <= 0:
        return 0
    item = ShopItem.objects.filter(slug=STREAK_FREEZE_SLUG).first()
    if not item:
        return 0
    inv = InventoryItem.objects.select_for_update().filter(profile=profile, item=item).first()
    if not inv or inv.quantity < needed:
        return 0
    inv.quantity -= needed
    if inv.quantity == 0:
        inv.delete()
    else:
        inv.save(update_fields=['quantity', 'updated_at'])
    StreakFreezeLog.objects.create(
        profile=profile, days_covered=needed, streak_before=streak_before,
        note=f"{needed} kunlik uzilish avtomatik qoplandi",
    )
    return needed


def decay_stale_streaks(today=None):
    """Set streak to 0 for profiles whose gap can no longer be bridged by owned freezes.

    `update_streak` only runs when the learner comes back, so without this a learner who
    left weeks ago kept their old streak forever (and got "your streak is at risk" every
    night). Freezes are not spent here: the learner may still return and use them.
    Returns the number of profiles reset."""
    from datetime import timedelta

    from django.db.models import Sum
    from django.utils import timezone

    today = today or timezone.localdate()
    stale = Profile.objects.filter(streak__gt=0, last_active_date__lt=today - timedelta(days=1))
    freezes = dict(InventoryItem.objects.filter(item__slug=STREAK_FREEZE_SLUG, profile__in=stale)
                   .values('profile').annotate(n=Sum('quantity')).values_list('profile', 'n'))
    reset_ids = [pid for pid, last in stale.values_list('id', 'last_active_date')
                 if freezes.get(pid, 0) < (today - last).days - 1]
    if reset_ids:
        Profile.objects.filter(id__in=reset_ids).update(streak=0)
    return len(reset_ids)
