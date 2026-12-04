# flatten() crashes with RecursionError on strings

`flatten(["a", ["b", ["c"]]])` crashes with `RecursionError: maximum
recursion depth exceeded`. Only lists and tuples should be flattened; strings
and other values (dicts, for example) should be kept as single items.
