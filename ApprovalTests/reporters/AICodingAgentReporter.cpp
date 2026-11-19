#include "ApprovalTests/reporters/AICodingAgentReporter.h"
#include "ApprovalTests/utilities/SystemUtils.h"

#include <algorithm>

namespace ApprovalTests
{
    AICodingAgentReporter::AICodingAgentReporter(std::shared_ptr<Reporter> reporter,
                                                 Environment environment)
        : m_reporter(reporter), m_environment(environment)
    {
    }

    bool AICodingAgentReporter::report(std::string received, std::string approved) const
    {
        if (!isRunningUnderAICodingAgent(m_environment))
        {
            return false;
        }
        m_reporter->report(received, approved);
        // Return true regardless of whether our report succeeded or not,
        // so that no later reporters run.
        return true;
    }

    bool AICodingAgentReporter::isRunningUnderAICodingAgent()
    {
        return isRunningUnderAICodingAgent(systemEnvironment());
    }

    bool
    AICodingAgentReporter::isRunningUnderAICodingAgent(const Environment& environment)
    {
        const std::vector<std::string> valuesMeaningNotSet = {
            "", "0", "f", "F", "false", "FALSE", "False"};
        for (const auto& variable : environmentVariables())
        {
            const auto value = environment(variable);
            const bool notSet = std::find(valuesMeaningNotSet.begin(),
                                          valuesMeaningNotSet.end(),
                                          value) != valuesMeaningNotSet.end();
            if (!notSet)
            {
                return true;
            }
        }
        return false;
    }

    std::vector<std::string> AICodingAgentReporter::environmentVariables()
    {
        return {
            // begin-snippet: supported_ai_coding_agent_env_vars
            "AI_AGENT",               // generic opt-in
            "APPROVAL_TESTS_AGENT",   // generic opt-in
            "CLAUDECODE",             // Claude Code
            "CLAUDE_CODE_ENTRYPOINT", // Claude Code
            "CODEX_SANDBOX",          // OpenAI Codex CLI
            "CURSOR_AGENT",           // Cursor
            "CURSOR_TRACE_ID",        // Cursor
            "GEMINI_CLI",             // Gemini CLI
            "OPENCODE"                // opencode
            // end-snippet
        };
    }

    AICodingAgentReporter::Environment AICodingAgentReporter::systemEnvironment()
    {
        return
            [](const std::string& name) { return SystemUtils::safeGetEnv(name.c_str()); };
    }
}
