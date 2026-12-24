# Founder pitch panel

Branch `experiment/yc-panel` is a standalone extra-credit demo based on the tutor-reliability milestone. Follow README.md, choose **Pitch coach**, then pick an interviewer before starting.

These are original comic characters inspired by public startup-advice archetypes. All use the normal synthetic voice. The examples and jokes are fictional. No voice cloning, sponsorship or real quotes.

| Parody | What the interview tests |
| --- | --- |
| Paul Graham, the essayist | Can you name one desperate user and describe their old workflow? |
| Michael Seibel, the operator | Can you show payment and repeat demand? |
| Dalton Caldwell, the skeptic | Can you beat an existing workaround and prove willingness to switch? |

Pitch a bakery forecasting tool, answer each of two live questions, and look for three short feedback lines. Each persona has two scripted opening jokes and a distinct question focus. The Gateway writes the actual questions and feedback from the conversation. Classic coach skips the comedy. Try the same pitch with two interviewers to hear how they probe different assumptions.

## Validation

A live text run on the Gateway with the same bakery pitch and two founder answers per persona initially produced extra questions. The revised prompt gives the model the earlier questions and founder statements without the scripted jokes. It also requests the exact output shape for the current stage. All three interviews then completed with two single questions and three feedback lines. The browser test verifies that selecting the skeptic sends the corresponding persona to the server.

A validation check retries unexpected numeric figures written in digits. The model can still overinterpret an answer, confuse details or invent a quantity in words. Treat this as practice feedback and check claims against the transcript.
