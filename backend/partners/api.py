from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from accounts.permissions import IsSuperAdminWithMFA as IsSuperAdmin
from b2b_ads.advertiser import IsApprovedAdvertiser

from . import services
from .models import PartnerCommission, PartnerProgram
from .services import PartnerError


def _link(program):
    base = (getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')
    return f"{base}/register?ref={program.code}"


@api_view(['GET'])
@permission_classes([AllowAny])
def resolve_api(request, code):
    """Ro'yxatdan o'tish sahifasi: kim taklif qilgani va komissiya borligi ochiq aytiladi."""
    program = services.resolve(code)
    if program is None:
        return Response({'error': 'not_found'}, status=404)
    return Response({'center_name': program.center.name, 'disclosure': program.disclosure,
                     'is_partner_referral': True})


@api_view(['GET', 'POST'])
@permission_classes([IsApprovedAdvertiser])
def my_program_api(request):
    center = request.ad_center
    if request.method == 'POST':
        from b2b_ads.advertiser import owner_only
        denied = owner_only(request)
        if denied:
            return denied
        if not services._flag():
            return Response({'error': "Hamkorlik dasturi hozircha yopiq."}, status=403)
        program = services.apply_for_program(center)
        return Response({**services.program_summary(program), 'link': _link(program)}, status=201)
    program = PartnerProgram.objects.filter(center=center).first()
    if program is None:
        return Response({'program': None, 'enabled': services._flag()})
    return Response({'program': {**services.program_summary(program), 'link': _link(program)},
                     'enabled': services._flag()})


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def admin_programs_api(request):
    qs = PartnerProgram.objects.select_related('center').order_by('-created_at')[:200]
    return Response({'programs': [{'id': p.pk, 'center': p.center.name, **services.program_summary(p)} for p in qs]})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def admin_program_action_api(request, pk, action):
    program = get_object_or_404(PartnerProgram, pk=pk)
    try:
        if action == 'approve':
            services.approve_program(program, request.user, request.data.get('commission_percent', 0))
        elif action == 'suspend':
            services.suspend_program(program, request.user)
        else:
            return Response({'error': "Noma'lum amal."}, status=404)
    except (PartnerError, ArithmeticError, ValueError) as e:
        return Response({'error': str(e)}, status=400)
    return Response(services.program_summary(program))


@api_view(['GET'])
@permission_classes([IsSuperAdmin])
def admin_commissions_api(request):
    status = request.query_params.get('status', 'pending')
    qs = PartnerCommission.objects.select_related('program__center').filter(status=status)[:200]
    return Response({'commissions': [{
        'id': c.pk, 'center': c.program.center.name, 'payment_id': c.payment_id,
        'base_amount': str(c.base_amount), 'percent': str(c.percent), 'amount': str(c.amount),
        'status': c.status, 'created_at': c.created_at.isoformat(),
    } for c in qs]})


@api_view(['POST'])
@permission_classes([IsSuperAdmin])
def admin_commission_action_api(request, pk, action):
    c = get_object_or_404(PartnerCommission, pk=pk)
    try:
        c = services.review_commission(c, request.user, action, str(request.data.get('reference', '')),
                                       str(request.data.get('note', '')))
    except PartnerError as e:
        return Response({'error': str(e)}, status=400)
    return Response({'id': c.pk, 'status': c.status})
