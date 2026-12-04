# Lookups fail for values that are in the list

`find([1, 3, 5, 7], 7)` and `find([1, 3, 5, 7], 1)` return -1, and a list with
one item never finds it. Because of this, `PriceTable.price_for` says "unknown
SKU" for some products that definitely exist.
