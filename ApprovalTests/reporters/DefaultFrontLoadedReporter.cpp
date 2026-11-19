#include "ApprovalTests/reporters/DefaultFrontLoadedReporter.h"
#include "ApprovalTests/reporters/AICodingAgentReporter.h"
#include "ApprovalTests/reporters/CIBuildOnlyReporter.h"

namespace ApprovalTests
{
    DefaultFrontLoadedReporter::DefaultFrontLoadedReporter()
        : FirstWorkingReporter({new AICodingAgentReporter(), new CIBuildOnlyReporter()})
    {
    }
}
