from app.services.classification_service import ClassificationService

class ClassificationServiceImpl(ClassificationService):
    """
    Concrete implementation of the ClassificationService interface.
    """
    async def get_rules(self) -> dict:
        return {"message": "Classification rules implementation"}
