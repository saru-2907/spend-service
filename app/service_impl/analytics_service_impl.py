from app.services.analytics_service import AnalyticsService

class AnalyticsServiceImpl(AnalyticsService):
    """
    Concrete implementation of the AnalyticsService interface.
    """
    async def get_spend_summary(self) -> dict:
        return {"message": "Spend summary implementation"}
