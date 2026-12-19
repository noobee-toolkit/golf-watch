# Golf Watch in Flagline

1. Copy `zz_golfwatch.js` into `flagline/site/js/`.
2. In Flagline's page, add after its other `<script>` tags: `<script src="js/zz_golfwatch.js"></script>`
3. A **Watch** item appears under **Swing**. It shows Golf Watch (spoiler-free feed, storylines, lessons) inside Flagline.

From the swing analyser, when a fault is flagged:

```js
GolfWatch.openLessons('slice')                     // by key
GolfWatch.openLessons('Slice from an out-to-in path with the face open to it')  // or Flagline's own sentence
```

Keys: slice, hook, push, pull, fat, thin, top, shank, over_the_top, early_extension, sway, reverse_pivot,
flip, chicken_wing, strike. Skills (Flagline Train sections): `GolfWatch.open('#/lessons/skill:putting')`.

Flagline's Android app and HTTPS site can only load Golf Watch over HTTPS: run `tailscale serve 8765` on the
machine running Golf Watch and set `localStorage.setItem('gw.server', 'https://<name>.ts.net')` once.
