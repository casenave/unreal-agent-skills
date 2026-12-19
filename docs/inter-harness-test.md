# Acceptance test
1. Install the managed instruction block with scripts/Install-AgentInstructions.ps1 (preview, then -Apply); paste common.md and chatgpt.md into the existing ChatGPT project instructions without deleting safeguards. Restart local sessions.
2. In each harness ask it to discover all ten skills, read skill-maintenance and the visual-review image-transport reference, and describe its contribution route. Report actual access failures and local HEAD if available.
3. During a real workflow identify a verified reusable lesson. Publish via topic branch and PR; validate locally and obtain merge authorization. Record the exact changed passage and merged revision.
4. Wait for scheduled sync; inspect sync-status.txt and Publish-Skills.ps1 -CheckOnly on both PCs. Without restarting Unreal, request GetCapabilities again and compare the changed passage with main. Start fresh local sessions and compare the same passage. Test an existing session separately; do not assume cache invalidation.
5. Repeat with a real local-agent contribution and read it through ChatGPT MCP. No artificial lesson, scene edit or hosted CI is required.
Instruction changes themselves require rerunning the local installer or updating the ChatGPT project block; skill changes are automatically distributed.
