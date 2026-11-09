class GatewayError(Exception):
    pass

class RetryableError(GatewayError):
    pass

class NonRetryableError(GatewayError):
    pass
