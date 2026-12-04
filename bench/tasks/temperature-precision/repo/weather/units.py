"""Temperature conversions."""


def c_to_f(c: float) -> float:
    return c * 9 / 5 + 32


def f_to_c(f: float) -> float:
    return (f - 32) * 5 // 9


def convert(value: float, to_unit: str) -> float:
    if to_unit == "F":
        return c_to_f(value)
    if to_unit == "C":
        return f_to_c(value)
    raise ValueError(f"unknown unit: {to_unit}")


def format_temp(value: float, unit: str = "C") -> str:
    return f"{value:.1f}°{unit}"
