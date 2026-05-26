from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .serializers import TenantUserSerializer


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            profile = request.user.tenant_profile
            return Response(TenantUserSerializer(profile).data)
        except Exception:
            return Response({'error': 'No tenant profile found'}, status=404)
