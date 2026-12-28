# Which branch should I try?

Use **experiment/live-settings** to tune recognition during a call. **experiment/session-review** is the fallback with fixed settings per session. The tutor and classic pitch coach work in this build. The optional comedy panel lives on its own branch.

| GitHub branch | What to try | Based on |
| --- | --- | --- |
| [main](https://github.com/nishantd/voice-agent-aai/tree/main) | Stable tutor and two-question founder exercise | Original delivery |
| [milestone/voice-evaluation](https://github.com/nishantd/voice-agent-aai/tree/milestone/voice-evaluation) | Run the browser replay harness and export turn timing | main |
| [milestone/tutor-reliability](https://github.com/nishantd/voice-agent-aai/tree/milestone/tutor-reliability) | Compare pause settings and test short language switches | voice-evaluation |
| [experiment/customer-scenarios](https://github.com/nishantd/voice-agent-aai/tree/experiment/customer-scenarios) | Read the ranked customer hypotheses and run paired transcription tests for pauses, interruptions, language hints and vocabulary | tutor-reliability |
| [milestone/live-playground](https://github.com/nishantd/voice-agent-aai/tree/milestone/live-playground) | Tune recognition and inject learner audio through the live browser pipeline without keeping a session archive | customer-scenarios |
| [experiment/session-review](https://github.com/nishantd/voice-agent-aai/tree/experiment/session-review) | Compare saved sessions, inspect transcripts and listen to both sides in their original timing | live-playground |
| [experiment/live-settings](https://github.com/nishantd/voice-agent-aai/tree/experiment/live-settings) | Change recognition controls during a session and see timestamped changes alongside turn timing | session-review |
| [experiment/yc-panel](https://github.com/nishantd/voice-agent-aai/tree/experiment/yc-panel) | Try the three parody interviewers and answer two questions before getting feedback | tutor-reliability |

## Switch builds

Stop the server first. From a clean checkout run `git fetch origin`, then `git switch experiment/live-settings` or `git switch experiment/session-review`. Run `uv sync --locked`, restart with `uv run python main.py`, then reload localhost:9000. The same project key works on each branch.

Session files stay on the server when you change branches. Each session directory includes its own ignore rule. To keep private files entirely outside the checkout, export LINGO_SESSIONS_DIR before starting Python.

## Recommended demo

1. Ask the customer whether learners get cut off while searching for words. Agree on a phrase and where the learner should pause.
2. In the live settings build choose **Balanced** and check **Save both voices**. Say “How do I … order a coffee in Spanish?” with a thinking pause. Wait for the tutor to finish.
3. Choose **Longer pauses** while still connected and repeat the same request. End the session and open **Sessions**. Use the change history and turn labels to compare the two attempts. Discuss whether fewer cutoffs justify the wait. Two spoken attempts can differ, so use the [evaluation harness](evaluation/README.md) for a controlled comparison.
4. Repeat for the customer's highest-priority phrase using [these scenarios](CUSTOMER_PROBLEMS.md). Keep the founder parody for a separate optional demo.
