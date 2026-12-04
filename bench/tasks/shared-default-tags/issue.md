# Tags leak between articles

After tagging one article "python", every other article that was created
without tags also shows the "python" tag. `Library.tagged("python")` returns
articles that were never tagged with it.
