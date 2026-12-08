# CLI tables are misaligned for some names

Our `report` command prints tables whose column borders don't line up when a
cell contains a name with an accent typed as a combining mark (like "José"
entered as "Jose" + U+0301), or Japanese/Chinese characters, or emoji. Long
Japanese names also stick out past the column limit instead of being cut off.
Columns should line up the way they look in a terminal.
