# Token economy

| Default scope | Reported token target |
|---|---:|
| Trivial | 30,000 |
| Low / small fix | 100,000 |
| Normal feature | 250,000 |
| Complex feature | 500,000 |
| High risk | 1,000,000 |
| Signal Desk-sized application, explicit override | 1,500,000 |

Use vikash budget --tokens 1500000 for the application target or --tokens 0 to restore classification. The override applies to each task in this project. Starts have a separate lifetime cap per project. Raising a token target does not raise the start cap.

A completed exec turn may report input, cached input, output and reasoning output. Studio counts input plus output once per execution, retaining the final reported turn counter. Cached input is included in input. Uncached input is input minus cached input when both are known. Reasoning output is a breakdown. Missing counters stay unknown. The budget view reports a lower bound and missing execution count. V6 usage without attempt identifiers remains historical only.

Studio emits threshold events after recorded usage at 70 percent, saves a checkpoint reference at 90 percent and blocks additional model stages at 100 percent. A human can raise the cap after review. Deterministic tests never use a model budget. These checks happen between executions. Unreported usage, multiple billed calls inside one invocation and a single large turn can exceed the target.

Context is ranked by symbol, docstring and file matches, related nodes and recent relevant notes. A source excerpt allowance of 1,500 / 3,500 / 7,000 characters applies in Economy / Balanced / Thorough. Instructions, safety, objective, criteria and brief are separate. The ledger records supplied characters and differences for repeated stages. This is not the provider context window or a token estimate. Full local evidence stays outside the worker prompt.

Use vikash usage --task ID for per-execution values. Run history and Analytics separate deterministic checks, human decisions and individual AI invocations. No subscription price, remaining quota or savings are inferred.

