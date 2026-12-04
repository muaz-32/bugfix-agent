# Free slots are wrong when meetings are added out of order

`merge([(5, 7), (1, 3), (2, 4)])` returns three intervals instead of
`[(1, 4), (5, 7)]`. Because of that, total busy time is overcounted and
`free_slots` shows times that are actually booked. It works when meetings are
added in time order.
