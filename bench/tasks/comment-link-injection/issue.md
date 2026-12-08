# Comments can contain links that run JavaScript

A user posted a comment with a link that runs JavaScript when clicked:
`[click me](javascript:alert(document.cookie))`. Another comment used a quote
in the URL to add its own attributes to the link:
`[x](https://example.com/"onmouseover="alert(1))`.

Links in comments should only work for `http`, `https` and `mailto` URLs;
anything else should be shown as plain text. Nothing in a link should be able
to break out of the HTML attribute it's put in.
