from typing import List, Dict, Any
from app.models.task import TaskState, StepStatus, TaskStatus, VerificationStatus
from app.core.prompts import scrub_credentials


class ResponseBuilder:
    """
    Implements Section 9: Final Response.
    Produces a concise, factual summary that strictly distinguishes between:
    - completed actions
    - prepared drafts
    - attempted but unsuccessful actions
    - actions that still need user approval
    - outcomes that could not be verified
    Includes key verified findings directly in the response.
    """

    @classmethod
    def build_summary(cls, task: TaskState) -> str:
        lines: List[str] = []

        # 1. Outcome Headline
        if task.status == TaskStatus.COMPLETED:
            if task.verification.status == VerificationStatus.VERIFIED:
                lines.append(f"### Outcome: Completed and Verified\n**Goal**: {task.goal}")
            else:
                lines.append(f"### Outcome: Completed with Unverified Outcome\n**Goal**: {task.goal}")
        elif task.status == TaskStatus.AWAITING_APPROVAL:
            lines.append(f"### Outcome: Paused - User Approval Required\n**Goal**: {task.goal}")
        elif task.status == TaskStatus.BLOCKED:
            lines.append(f"### Outcome: Blocked\n**Goal**: {task.goal}")
        elif task.status == TaskStatus.FAILED:
            lines.append(f"### Outcome: Failed\n**Goal**: {task.goal}")
        else:
            lines.append(f"### Outcome: In Progress\n**Goal**: {task.goal}")

        lines.append("")

        # 2. Key Verified Findings (Presenting the actual retrieved data / results)
        transit_report_md = cls._extract_transit_report(task)
        if transit_report_md:
            lines.append(transit_report_md)
            lines.append("")

        findings = cls._extract_key_findings(task)
        if findings:
            lines.append("#### Key Verified Results / Findings")
            for item in findings:
                lines.append(f"- {item}")
            lines.append("")

        # 3. Completed Actions
        drafts = [s for s in task.steps if s.status == StepStatus.COMPLETED and (s.tool_name == "draft_email" or s.tool_name == "create_draft_invoice")]
        completed_general = [s for s in task.steps if s.status == StepStatus.COMPLETED and s not in drafts]

        lines.append("#### Completed Actions")
        if completed_general:
            for s in completed_general:
                lines.append(f"- **Step {s.step_id}**: {s.description} `[{s.tool_name or 'internal'}]`")
        else:
            lines.append("- None")
        lines.append("")

        # 4. Prepared Drafts (Explicitly separated per Section 5 & 9)
        lines.append("#### Prepared Drafts")
        if drafts or task.drafts:
            for s in drafts:
                lines.append(f"- **Draft**: {s.description} (Prepared and saved; not dispatched without approval)")
            for d in task.drafts:
                lines.append(f"- **Draft item**: {d.get('type', 'Item')} - {d.get('details', '')}")
        else:
            lines.append("- None")
        lines.append("")

        # 5. Actions Still Needing User Approval
        lines.append("#### Actions Requiring Approval")
        if task.pending_approval:
            appr = task.pending_approval
            lines.append(f"- **Action**: `{appr.action}`")
            if appr.recipient:
                lines.append(f"  - **Recipient**: {appr.recipient}")
            if appr.target:
                lines.append(f"  - **Target**: {appr.target}")
            if appr.amount:
                lines.append(f"  - **Amount**: {appr.amount}")
            lines.append(f"  - **Impact**: {appr.impact_description}")
            lines.append(f"  - **Prompt**: {appr.prompt_for_approval}")
        else:
            lines.append("- None")
        lines.append("")

        # 6. Attempted But Unsuccessful Actions
        unsuccessful = [s for s in task.steps if s.status in [StepStatus.BLOCKED, StepStatus.SKIPPED] or s.error]
        lines.append("#### Attempted But Unsuccessful / Skipped Actions")
        if unsuccessful:
            for s in unsuccessful:
                reason = s.error or s.result or "Skipped or blocked"
                lines.append(f"- **Step {s.step_id} ({s.description})**: Status `{s.status.value}` - {reason}")
        else:
            lines.append("- None")
        lines.append("")

        # 7. Verification Evidence
        lines.append("#### Verification Evidence")
        v = task.verification
        if v.status == VerificationStatus.VERIFIED:
            lines.append(f"- **Status**: Verified")
            lines.append(f"- **Evidence**: {v.evidence}")
        elif v.status == VerificationStatus.FAILED:
            lines.append(f"- **Status**: Verification Failed")
            lines.append(f"- **Evidence**: {v.evidence}")
        else:
            lines.append(f"- **Status**: Unverified")
            lines.append(f"- **Evidence**: {v.evidence or 'Outcome could not be independently verified against user requirements.'}")

        raw_summary = "\n".join(lines)
        return scrub_credentials(raw_summary)

    @classmethod
    def _extract_key_findings(cls, task: TaskState) -> List[str]:
        findings: List[str] = []
        for step in task.steps:
            if step.status != StepStatus.COMPLETED or not step.result or not isinstance(step.result, dict):
                continue
            output = step.result.get("output")
            if not output or not isinstance(output, dict):
                continue

            # Web search results
            if "results" in output and isinstance(output["results"], list):
                for r in output["results"][:4]:
                    title = r.get("title", "")
                    company = f" at {r['company']}" if r.get("company") else ""
                    loc = f" ({r['location']})" if r.get("location") else ""
                    url = f" — [Link]({r['url']})" if r.get("url") else ""
                    findings.append(f"**{title}**{company}{loc}{url}")

            # Email search results
            if "emails" in output and isinstance(output["emails"], list):
                for m in output["emails"][:3]:
                    findings.append(f"**Email from {m.get('sender')}**: \"{m.get('subject')}\"")

            # File read results
            if "raw_content" in output:
                raw = output["raw_content"]
                snippet = raw if len(raw) < 200 else raw[:200] + "..."
                findings.append(f"**File Content ({output.get('path')})**: {snippet}")

            # Screenshot result
            if "url" in output and "filename" in output and output["filename"].endswith(".png"):
                findings.append(f"**Desktop Screenshot Captured**: [{output['filename']}]({output['url']}) ({output.get('width', 1920)}x{output.get('height', 1080)}, {output.get('size_bytes', 0)} bytes)\n\n![Screenshot Preview]({output['url']})")

            # Terminal execution output
            if "command" in output and "stdout" in output:
                cmd_out = output.get("stdout") or "(Command executed with no stdout)"
                findings.append(f"**Executed Command**: `{output['command']}`\n```\n{cmd_out[:400]}\n```")

            # Python code output
            if "code" in output and "output" in output:
                findings.append(f"**Python Output**:\n```\n{output['output'][:400]}\n```")

            # Downloaded file result
            if "destination_path" in output and "size_bytes" in output:
                findings.append(f"**File Downloaded**: `{output['destination_path']}` ({output['size_bytes']} bytes)")

            # Internship research opportunities
            if "opportunities" in output and isinstance(output["opportunities"], list):
                for opp in output["opportunities"]:
                    findings.append(
                        f"**{opp.get('company')}** — *{opp.get('role')}*\n"
                        f"  - **Eligibility**: {opp.get('eligibility')}\n"
                        f"  - **Deadline**: `{opp.get('deadline')}` | **Location**: {opp.get('location')}\n"
                        f"  - **Apply Link**: [{opp.get('application_link')}]({opp.get('application_link')})\n"
                        f"  - **Contact**: `{opp.get('contact_email')}`"
                    )

            # Spreadsheet / Transit CSV results
            if "download_url" in output and ("filename" in output or "csv_filename" in output):
                fname = output.get("filename") or output.get("csv_filename")
                row_cnt = output.get("row_count", len(output.get("rows", [])))
                findings.append(
                    f"**Generated Spreadsheet**: [{fname}]({output['download_url']}) ({row_cnt} entries, {output.get('size_bytes', 0)} bytes)\n"
                    f"  - **Download CSV**: [Click here to download `{fname}`]({output['download_url']})"
                )

            # Transit Authority Proposal submission
            if "proposal_id" in output and "target_routes" in output:
                findings.append(
                    f"**Transport Authority Proposal (`{output['proposal_id']}`)**: {output.get('proposal_title')} "
                    f"— Routes: `{output.get('target_routes')}` | Status: `{output.get('status')}` (Live service modified: `{output.get('live_service_modified')}`)"
                )

            # Email draft results
            if "draft_id" in output and "recipient" in output and "subject" in output:
                findings.append(
                    f"**Prepared Email Draft (`{output.get('draft_id')}`)**:\n"
                    f"  - **To**: `{output.get('recipient')}`\n"
                    f"  - **Subject**: {output.get('subject')}\n"
                    f"  - **Preview**: *\"{output.get('body', '')[:140]}...\"*"
                )

            # Financial balance
            if "balance" in output:
                findings.append(f"**Account Balance**: ${output['balance']:.2f} {output.get('currency', 'USD')}")

        return findings

    @classmethod
    def _extract_transit_report(cls, task: TaskState) -> str:
        for step in task.steps:
            if step.status == StepStatus.COMPLETED and isinstance(step.result, dict):
                out = step.result.get("output")
                if isinstance(out, dict) and out.get("report_markdown"):
                    return str(out["report_markdown"])
        return ""
