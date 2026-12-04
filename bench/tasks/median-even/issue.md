# Median is wrong for an even number of values

`describe([1, 2, 3, 4])` reports a median of 3. For an even number of values the
median should be the average of the two middle values (2.5 here).
