# The last few items never show up

With 21 orders and 10 per page we only get 2 pages, so order #21 can't be
reached: `paginate(orders, 3)` raises "page 3 out of range". A partial last
page should still count as a page.
