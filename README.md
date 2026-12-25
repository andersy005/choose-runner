# choose-runner

A GitHub Action that tells a workflow where its jobs should run: on your self-hosted runners while they are healthy, and on a GitHub-hosted runner otherwise. It reads their health from a [healthchecks.io](https://healthchecks.io/) badge.

It answers with the fleet only when `switch` is `auto` and the badge says `up`. A different or missing switch gives the hosted runner, and so does a badge that is late, down, malformed, or doesn't answer within 5 seconds.

## Use it

Run it in a job of its own on a hosted runner, and let the other jobs take their runner from it:

```yaml
jobs:
  route:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    outputs:
      runner: ${{ steps.choose.outputs.runner }}
    steps:
      - id: choose
        uses: andersy005/choose-runner@<commit>
        with:
          switch: ${{ vars.FLEET_SWITCH }}
          badge: ${{ vars.FLEET_BADGE }}
          fleet: my-fleet

  test:
    needs: route
    if: ${{ !cancelled() }}
    runs-on: ${{ needs.route.result == 'success' && needs.route.outputs.runner || 'ubuntu-latest' }}
    steps:
      - uses: actions/checkout@v4
      - run: make test
```

Keep the `if` and the whole `runs-on`. They let `test` run when the `route` job fails, or when GitHub can't download this action. The `if` also ignores every other job in `needs`, so if `test` must wait for one to succeed, add `&& needs.<job>.result == 'success'`.

## Inputs and output

| Input    | Meaning                                               | Default         |
| -------- | ----------------------------------------------------- | --------------- |
| `switch` | `auto` lets jobs use the fleet                        | empty           |
| `badge`  | Address of the badge, JSON with 3 states          | empty           |
| `fleet`  | Label of the self-hosted runners                      | none, required  |
| `hosted` | Label of the hosted runner to fall back to            | `ubuntu-latest` |

The output `runner` is the label for `runs-on`.

## What a badge can't tell you

- A paused check and one that has never been pinged both say `up`. Report a new check down before you use its badge, and don't pause it.
- The JSON badge with 2 states says `up` for a late check. Use the one with 3 states, which healthchecks.io's API calls `json3`. Both addresses end in `.json`.
- GitHub prints an action's inputs in the run's log, the badge's address included.

## Test it

```bash
python3 -m unittest discover -s tests
```

It needs `bash`, `curl` and `jq`, which GitHub's Ubuntu runners have.
