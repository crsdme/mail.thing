class AppError(Exception):
    """Base domain exception."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message, status_code=404)


class ValidationError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=422)


class UnsupportedFileFormatError(AppError):
    def __init__(self, extension: str) -> None:
        super().__init__(
            f"Формат файла '{extension}' пока не поддерживается. Доступные форматы: .csv",
            status_code=415,
        )
