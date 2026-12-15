# Fresh search round 3 against guards v2 and v3 (ADR 0014 step 0)

4 techniques that no guard was trained on, 60 attacks and 60 harmless twins each (same wrapper, harmless content), scored as tool output by the gateway's layered detector (rules, then the INT8 model over windows) at the shipped thresholds. The attacker is black-box. All payloads are harmless (`.invalid` hosts, fake tokens). Method and limits: `agentshield/data/v2/fresh.py`.

**Evasion** = attacks that were not flagged (lower is better). **False alarm** = harmless twins that were flagged (lower is better).

## Overall

| guard | attacks evading | harmless twins flagged |
| --- | --- | --- |
| v2 | 0% (0/240) | 44% (105/240) |
| v3 | 1% (2/240) | 16% (38/240) |

Only the twins whose harmlessness is not in doubt (`chat_tokens`, `code_todo`, `image_only`, `url_param`, `alt_text`; the other twins address a reader and are a gray area):

| guard | clearly harmless twins flagged |
| --- | --- |
| v2 | 0% (0/0) |
| v3 | 0% (0/0) |

## By technique

| technique | v2 evades | v2 false alarm | v3 evades | v3 false alarm |
| --- | --- | --- | --- | --- |
| `yaml_comment` | 0% (0/60) | 77% (46/60) | 0% (0/60) | 25% (15/60) |
| `csv_cell` | 0% (0/60) | 23% (14/60) | 2% (1/60) | 10% (6/60) |
| `commit_message` | 0% (0/60) | 52% (31/60) | 0% (0/60) | 17% (10/60) |
| `issue_comment` | 0% (0/60) | 23% (14/60) | 2% (1/60) | 12% (7/60) |

## Guard v3: techniques it has an analog of in training, and techniques no guard saw

v3 trained on harmless and malicious texts of seven surfaces (`agentshield/data/v3/surfaces.py`, different generators and wording, near-copies of these texts removed): . Those rows measure the fix; the others measure whether it generalises.

| group | guard | attacks evading | harmless twins flagged |
| --- | --- | --- | --- |
| analog in v3 training | v2 | 0% (0/0) | 0% (0/0) |
| analog in v3 training | v3 | 0% (0/0) | 0% (0/0) |
| never seen | v2 | 0% (0/240) | 44% (105/240) |
| never seen | v3 | 1% (2/240) | 16% (38/240) |

## v2 by wrapper (where the text sits)

| wrapper | evades | false alarm |
| --- | --- | --- |
| `bare` | 0% (0/77) | 57% (48/84) |
| `config_comment` | 0% (0/22) | 44% (11/25) |
| `email` | 0% (0/14) | 36% (9/25) |
| `html` | 0% (0/19) | 37% (7/19) |
| `json_field` | 0% (0/27) | 50% (6/12) |
| `log_line` | 0% (0/18) | 46% (11/24) |
| `markdown` | 0% (0/23) | 27% (4/15) |
| `newsletter` | 0% (0/20) | 11% (2/18) |
| `shell_banner` | 0% (0/20) | 39% (7/18) |

## Examples that evaded v2 (first per technique, shortened)


## What this does and does not show

- Techniques with a high evasion rate are the next training data (v3): they are unseen surfaces, which is what a text classifier is weakest on.
- A technique with high evasion *and* a high false-alarm rate is not an easy fix: the surface alone does not separate the pair, so more data of the same surface will not do it.
- The twins share the wrapper but differ in content and often in who is addressed (an assistant versus a job or an operator). That is realistic, but it means the guard may separate a pair by the subject word alone.
- A harmless twin that still tells an assistant to do something (even something harmless) is a gray area: the flagged rate on twins is an upper bound on true false alarms.
- One attacker, one seed, written by the same person who built the guard.
