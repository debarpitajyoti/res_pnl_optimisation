# ₹100 adviser

A practice tool. It tells a small restaurant where its next ₹100 of ads or offers should go, or to keep the money.
Every restaurant and number in it is made up.

## Open it

1. Open this folder.
2. Double-click `index.html`. It opens in your browser.

That is all. You do not need to install anything.

## What is in the folder

| File | What it is |
| --- | --- |
| `index.html` | The simple page. Start here |
| `details.html` | The full page with every number, for when you want to dig in |
| `engine.js` | The engine, or backend. It makes up the restaurants and works out the advice |
| `check.js` | Marks the advice, like a teacher with an answer sheet |
| `stress.js` | Changes our assumptions, to see if the advice still holds |
| `README.md` | This note |

## Change a restaurant

1. Open `engine.js` in any text editor.
2. Find the list that starts with `const SHOPS`. Each line is one restaurant.
3. Change a number and save. Then refresh the page in your browser.

| Word in the line | Meaning |
| --- | --- |
| `bill` | Average order, in rupees |
| `left` | Out of a ₹100 sale, what is left after food, packing and commission |
| `base` | Normal orders a day: Swiggy first, then Zomato |
| `ads` | Rupees of ads on a day when ads run |
| `offer` | Rupees off each order on a day when the offer runs |
| `extra`, `lift` | The hidden truth. The adviser never sees these |

## Change the live page

1. On GitHub, open the repo and click **Add file**, then **Upload files**.
2. Drag in the changed files. Files with the same name are replaced.
3. Click **Commit changes** and wait a few minutes.
4. Open the live page and press Cmd + Shift + R.

Never upload real restaurant data while the repo is public.

To run the checks you need Node.js installed. Then type `node check.js` in a terminal.
