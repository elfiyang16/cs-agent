---
description: Draft a pull request summary for the current branch.
dynamic_context:
  - type: command
    command: "git log --oneline main..HEAD"
  - type: command
    command: "git branch --show-current"
---

# Pull Request Summary

## Usage
```
/pr $ARGUMENTS
```

## Workflow

Review the branch name and commit list before writing the PR body.
Summarize the user-facing behavior change first, then implementation details.

Include:
1. A concise summary of the change.
2. Important files or modules touched.
3. Relevant phase or eval area, if applicable.
4. Test commands run and any known gaps.

Use this template:

```markdown
## Summary
Describe the outcome in one or two sentences.

## Changes
List the main code, prompt, eval, or documentation changes.

## Phase
Name the related project phase or write `N/A`.

## Test plan
List commands run and manual checks performed.
```

Keep the PR description factual and easy for reviewers to scan.
