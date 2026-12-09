"""Feature gate. Panel FeatureFlag 'ildiz_ai_tutor' (default: off, superadmin beta only)."""
FLAG_KEY = 'ildiz_ai_tutor'


def tutor_enabled(user):
    from panel.models import FeatureFlag
    if not user or not user.is_authenticated:
        return False
    row = FeatureFlag.get_all_cached().get(FLAG_KEY)
    if row is None:
        return False
    if row.get('admin_only'):
        profile = getattr(user, 'profile', None)
        return bool(user.is_superuser or getattr(profile, 'is_superadmin', False))
    return bool(row.get('is_enabled'))
