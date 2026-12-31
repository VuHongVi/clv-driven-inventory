# What the AI got wrong, and how it was caught

AI wrote code, tests and text in this project. Its output is a draft until it is checked. These mistakes were in a draft or in a published version. A separate review, which compared the text with the code and the results, or an automated check found them.

| What was wrong | How it was caught | What changed |
|---|---|---|
| The headline saving of £122,958 a year assumes that every bulk customer accepts a delivery date, and the text did not say so. | The review asked what the number depends on | The README gives both cases: £122,958 if all accept, £55,349 if half do. |
| Bulk orders were valued at the average price. They were invoiced 17% below it. | The review recomputed the saving at the invoiced prices | The lower savings, about £92,000 and £53,000, are stated with the limits. |
