# Checkout keeps charging the old price

After an admin changes a product's price, checkout keeps charging the old price
until the server restarts. To reproduce: look at the product (which loads its
price), change the price with `Catalog.set_price`, then check out. The cart
total uses the old price.
