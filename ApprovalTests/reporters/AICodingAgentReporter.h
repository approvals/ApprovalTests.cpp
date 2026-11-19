#pragma once

#include "ApprovalTests/core/Reporter.h"
#include "ApprovalTests/reporters/TextDiffReporter.h"

#include <functional>
#include <memory>
#include <string>
#include <vector>

namespace ApprovalTests
{
    // A reporter which uses the supplied reporter, if the tests are being run by
    // an AI coding agent, such as Claude Code, Codex, Cursor or Gemini CLI.
    // By default, it prints the differences to the console, instead of opening a diff tool.
    class AICodingAgentReporter : public Reporter
    {
    public:
        // Returns the value of the named environment variable, or "" if it is not set.
        using Environment = std::function<std::string(const std::string&)>;

    private:
        std::shared_ptr<Reporter> m_reporter;
        Environment m_environment;

    public:
        explicit AICodingAgentReporter(
            std::shared_ptr<Reporter> reporter = std::make_shared<TextDiffReporter>(),
            Environment environment = systemEnvironment());

        bool report(std::string received, std::string approved) const override;

        static bool isRunningUnderAICodingAgent();
        static bool isRunningUnderAICodingAgent(const Environment& environment);

        static std::vector<std::string> environmentVariables();
        static Environment systemEnvironment();
    };
} // namespace ApprovalTests
