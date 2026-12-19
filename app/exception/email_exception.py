class EmailDeliveryError(Exception):
    def __init__(self, message: str = "Unable to send verification email"):
        super().__init__(message)