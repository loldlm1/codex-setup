# Verify corrections before repeating independent review

Keep the [integrated Story review](0003-review-the-integrated-story.md). Repeating it until both reports are empty can generate new subjective findings indefinitely. Matt’s [Story guidance](https://github.com/mattpocock/skills/blob/a4351dd7ce7ab86cc94a183efb05abaccbae2470/docs/engineering/implement-spec.md#L46-L48) recommends focused checks after fixes.

We give up an extra chance to spot missed defects when a correction stays within the reviewed design. Root verifies the evidence, records whether the assessment still applies and follows the [execution contract](../../workflow/execute.md#review-and-one-pr) when another pair is needed. The final candidate still needs [complete verification](../../workflow/execute.md#verification-ownership-and-cadence). Compare escaped defects, retries and total cost before claiming an improvement.
