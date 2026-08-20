from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from apps.common.response_utils import server_error_response
from .service import AnalyticsService
import traceback


class AnalyticsDashboardView(APIView):

    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def get(self, request):
        try:
            result = AnalyticsService.get_dashboard_analytics(request)
            return result.to_response()
        except Exception:
            print(f"Analytics dashboard error: {traceback.format_exc()}")
            return server_error_response()


class AnalyticsRefreshView(APIView):
    
    permission_classes = [IsAuthenticated]
    serializer_class = None
    
    def post(self, request):
        try:
            result = AnalyticsService.refresh_analytics(request)
            return result.to_response()
        except Exception:
            print(f"Analytics refresh error: {traceback.format_exc()}")
            return server_error_response()
