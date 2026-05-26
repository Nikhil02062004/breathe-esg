from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db.models import Sum, Count, Q

from .models import ActivityRow, AuditLog
from .serializers import ActivityRowSerializer, ActivityRowListSerializer


def log_action(activity_row, user, action, before_state, after_state, note=''):
    AuditLog.objects.create(
        activity_row=activity_row,
        user=user,
        action=action,
        before_state=before_state,
        after_state=after_state,
        note=note,
    )


class ActivityRowListView(APIView):
    """
    GET /api/activity/rows/
    Returns paginated list of ActivityRows for the authenticated tenant.
    Supports filtering by: status, scope, source_type, period (YYYY-MM format)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant = request.user.tenant_profile.tenant
        qs = ActivityRow.objects.filter(tenant=tenant).order_by('-period_start')

        # Filters
        status_filter = request.query_params.get('status')
        scope_filter = request.query_params.get('scope')
        source_filter = request.query_params.get('source_type')
        period = request.query_params.get('period')  # YYYY-MM
        search = request.query_params.get('search')

        if status_filter:
            qs = qs.filter(status=status_filter)
        if scope_filter:
            qs = qs.filter(scope=scope_filter)
        if source_filter:
            qs = qs.filter(source_type=source_filter.upper())
        if period:
            try:
                year, month = period.split('-')
                qs = qs.filter(period_start__year=year, period_start__month=month)
            except Exception:
                pass
        if search:
            qs = qs.filter(
                Q(description__icontains=search) |
                Q(location__icontains=search) |
                Q(source_row_id__icontains=search)
            )

        # Simple pagination
        page = int(request.query_params.get('page', 1))
        page_size = 50
        total = qs.count()
        qs = qs[(page - 1) * page_size: page * page_size]

        return Response({
            'count': total,
            'page': page,
            'page_size': page_size,
            'results': ActivityRowListSerializer(qs, many=True).data,
        })


class ActivityRowDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, pk):
        tenant = request.user.tenant_profile.tenant
        try:
            return ActivityRow.objects.get(id=pk, tenant=tenant)
        except ActivityRow.DoesNotExist:
            return None

    def get(self, request, pk):
        row = self.get_object(request, pk)
        if not row:
            return Response({'error': 'Not found'}, status=404)
        return Response(ActivityRowSerializer(row).data)

    def patch(self, request, pk):
        """Allow analyst to edit co2e_kg and analyst_note."""
        row = self.get_object(request, pk)
        if not row:
            return Response({'error': 'Not found'}, status=404)
        if row.status == 'LOCKED':
            return Response({'error': 'Row is locked for audit — cannot edit'}, status=403)

        before = {'co2e_kg': str(row.co2e_kg), 'analyst_note': row.analyst_note}
        changed = False

        new_co2e = request.data.get('co2e_kg')
        if new_co2e is not None:
            if not row.is_edited:
                row.original_co2e_kg = row.co2e_kg
            row.co2e_kg = new_co2e
            row.is_edited = True
            changed = True

        new_note = request.data.get('analyst_note')
        if new_note is not None:
            row.analyst_note = new_note
            changed = True

        if changed:
            row.save()
            after = {'co2e_kg': str(row.co2e_kg), 'analyst_note': row.analyst_note}
            log_action(row, request.user, 'EDITED', before, after)

        return Response(ActivityRowSerializer(row).data)


class ApproveRowView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        tenant = request.user.tenant_profile.tenant
        try:
            row = ActivityRow.objects.get(id=pk, tenant=tenant)
        except ActivityRow.DoesNotExist:
            return Response({'error': 'Not found'}, status=404)

        if row.status == 'LOCKED':
            return Response({'error': 'Already locked'}, status=400)

        before = {'status': row.status}
        row.status = 'APPROVED'
        row.approved_by = request.user
        row.approved_at = timezone.now()
        note = request.data.get('note', '')
        if note:
            row.analyst_note = note
        row.save()

        log_action(row, request.user, 'APPROVED', before, {'status': 'APPROVED'}, note)
        return Response({'status': 'approved', 'id': str(pk)})


class FlagRowView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        tenant = request.user.tenant_profile.tenant
        try:
            row = ActivityRow.objects.get(id=pk, tenant=tenant)
        except ActivityRow.DoesNotExist:
            return Response({'error': 'Not found'}, status=404)

        if row.status == 'LOCKED':
            return Response({'error': 'Row is locked for audit'}, status=400)

        reason = request.data.get('reason', '')
        if not reason:
            return Response({'error': 'reason is required'}, status=400)

        before = {'status': row.status}
        row.status = 'FLAGGED'
        row.flagged_reason = reason
        row.save()

        log_action(row, request.user, 'FLAGGED', before, {'status': 'FLAGGED', 'reason': reason})
        return Response({'status': 'flagged', 'id': str(pk)})


class SummaryView(APIView):
    """
    GET /api/activity/summary/
    Aggregated metrics for the dashboard header cards.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant = request.user.tenant_profile.tenant
        qs = ActivityRow.objects.filter(tenant=tenant)

        total_co2e = qs.aggregate(total=Sum('co2e_kg'))['total'] or 0
        by_scope = qs.values('scope').annotate(
            co2e=Sum('co2e_kg'), count=Count('id')
        ).order_by('scope')
        by_status = qs.values('status').annotate(count=Count('id')).order_by('status')
        by_source = qs.values('source_type').annotate(
            co2e=Sum('co2e_kg'), count=Count('id')
        )

        pending_count = qs.filter(status='PENDING').count()
        flagged_count = qs.filter(status='FLAGGED').count()

        return Response({
            'total_co2e_kg': float(total_co2e),
            'total_co2e_tonnes': float(total_co2e) / 1000,
            'by_scope': list(by_scope),
            'by_status': list(by_status),
            'by_source': list(by_source),
            'pending_count': pending_count,
            'flagged_count': flagged_count,
        })
