#include "doctest/doctest.h"
#include "ApprovalTests/Approvals.h"
#include "ApprovalTests/reporters/AICodingAgentReporter.h"
#include "FakeReporter.h"

#include <map>
#include <memory>
#include <string>
#include <vector>

using namespace ApprovalTests;

namespace
{
    AICodingAgentReporter::Environment
    environmentOf(const std::map<std::string, std::string>& variables)
    {
        return [variables](const std::string& name) {
            auto found = variables.find(name);
            return found == variables.end() ? std::string() : found->second;
        };
    }

    std::string yesOrNo(bool value)
    {
        return value ? "agent" : "not agent";
    }
}

TEST_CASE("AICodingAgentReporter detects each agent's environment variable")
{
    auto variables = AICodingAgentReporter::environmentVariables();
    variables.push_back("SOME_OTHER_VARIABLE");
    Approvals::verifyAll(
        "Variable set to 1 =>", variables, [](const std::string& name, std::ostream& os) {
            os << name << " => "
               << yesOrNo(AICodingAgentReporter::isRunningUnderAICodingAgent(
                      environmentOf({{name, "1"}})));
        });
}

TEST_CASE("AICodingAgentReporter treats false-like values as not set")
{
    std::vector<std::string> values = {
        "", "0", "f", "F", "false", "FALSE", "False", "1", "true", "yes", "anything"};
    Approvals::verifyAll("CLAUDECODE set to value =>",
                         values,
                         [](const std::string& value, std::ostream& os) {
                             os << "'" << value << "' => "
                                << yesOrNo(
                                       AICodingAgentReporter::isRunningUnderAICodingAgent(
                                           environmentOf({{"CLAUDECODE", value}})));
                         });
}

TEST_CASE("AICodingAgentReporter does nothing when no agent is running")
{
    auto fake = std::make_shared<FakeReporter>();
    AICodingAgentReporter reporter(fake, environmentOf({}));
    CHECK_FALSE(reporter.report("received.txt", "approved.txt"));
    CHECK_FALSE(fake->called);
}

TEST_CASE(
    "AICodingAgentReporter reports and stops later reporters when an agent is running")
{
    auto fake = std::make_shared<FakeReporter>(false);
    AICodingAgentReporter reporter(fake, environmentOf({{"CLAUDECODE", "1"}}));
    CHECK(reporter.report("received.txt", "approved.txt"));
    CHECK(fake->called);
}
