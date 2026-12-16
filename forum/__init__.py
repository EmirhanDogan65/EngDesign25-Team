class ApiError(Exception):
    def __init__(self, status, detail, **extra):
        super().__init__(detail)
        self.status = status
        self.body = dict(detail=detail, **extra)
