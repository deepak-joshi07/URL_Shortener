import resend

print("SDK location:", resend.__file__)

print(
    "Available error classes:",
    [name for name in dir(resend) if "Error" in name]
)