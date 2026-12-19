class RegistrationError(Exception):
    pass


class RegistrationChallengeNotFoundError(RegistrationError):
    pass


class RegistrationEmailMismatchError(RegistrationError):
    pass


class RegistrationChallengeAlreadyUsedError(RegistrationError):
    pass


class RegistrationChallengeInvalidatedError(RegistrationError):
    pass


class RegistrationChallengeNotVerifiedError(RegistrationError):
    pass


class RegistrationChallengeExpiredError(RegistrationError):
    pass

class InvalidRegistrationTokenError(RegistrationError):
    pass

class RegistrationChallengeAlreadyVerifiedError(RegistrationError):
    pass