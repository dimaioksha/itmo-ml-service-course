from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(self, detail: str, code: int = status.HTTP_400_BAD_REQUEST):
        super().__init__(status_code=code, detail=detail)


class InsufficientFundsError(AppError):
    def __init__(self, detail: str = "Недостаточно кредитов на балансе"):
        super().__init__(detail, code=status.HTTP_402_PAYMENT_REQUIRED)


class NotFoundError(AppError):
    def __init__(self, detail: str = "Ресурс не найден"):
        super().__init__(detail, code=status.HTTP_404_NOT_FOUND)


class ConflictError(AppError):
    def __init__(self, detail: str):
        super().__init__(detail, code=status.HTTP_409_CONFLICT)


class AuthError(AppError):
    def __init__(self, detail: str = "Не авторизован"):
        super().__init__(detail, code=status.HTTP_401_UNAUTHORIZED)


class ForbiddenError(AppError):
    def __init__(self, detail: str = "Доступ запрещён"):
        super().__init__(detail, code=status.HTTP_403_FORBIDDEN)
