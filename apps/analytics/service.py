from apps.common.response_builder import ResponseBuilder

from .utils.aggregator import (
    is_analytics_stale,
    get_cached_analytics,
    compute_and_cache_analytics,
)


class AnalyticsService:
    
    @staticmethod
    def get_dashboard_analytics(request):
        """Get analytics dashboard data with on-demand computation"""
        try:
            user = request.user
            
            # Extract date filter parameters
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            
            # Extract month and year for monthly project status
            month = request.query_params.get('month')
            year = request.query_params.get('year')
            
            # If date filters are provided, we need to recompute analytics for that period
            # Otherwise, use cached data if available
            if start_date and end_date:
                # Recompute analytics with custom date range
                analytics_data = get_cached_analytics(
                    user, 
                    start_date=start_date, 
                    end_date=end_date,
                    month=month,
                    year=year
                )
            else:
                # Check if analytics data is stale (older than 30 minutes)
                if is_analytics_stale(user):
                    # Compute and cache analytics (takes 2-3 seconds)
                    compute_and_cache_analytics(user)
                
                # Get cached analytics data (fast)
                analytics_data = get_cached_analytics(user, month=month, year=year)
            
            if analytics_data is None:
                return ResponseBuilder.error('analytics_computation_failed')
            
            return ResponseBuilder.success('analytics_retrieved', analytics_data)
            
        except Exception as e:
            print(f"Analytics dashboard error: {str(e)}")
            return ResponseBuilder.error('server_error')
    
    @staticmethod
    def refresh_analytics(request):
        """Force refresh analytics data"""
        try:
            user = request.user
            
            # Force compute and cache analytics
            compute_and_cache_analytics(user)
            
            # Get fresh analytics data
            analytics_data = get_cached_analytics(user)
            
            if analytics_data is None:
                return ResponseBuilder.error('analytics_computation_failed')
            
            return ResponseBuilder.success('analytics_refreshed', analytics_data)
            
        except Exception as e:
            print(f"Analytics refresh error: {str(e)}")
            return ResponseBuilder.error('server_error')
