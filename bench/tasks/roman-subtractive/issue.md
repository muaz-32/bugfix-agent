# to_int("IV") returns 6

Numerals that use subtractive notation (IV, IX, XL, XC, CD, CM) are parsed
wrong: `to_int("IV")` is 6 and `to_int("MCMXCIV")` is 2216 instead of 1994.
So `to_int(to_roman(n)) != n` for many numbers.
