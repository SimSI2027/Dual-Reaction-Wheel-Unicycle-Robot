using BalanceControl.App.Services;
using Microsoft.Extensions.Logging;

namespace BalanceControl.App.Tests;

public class FileLoggerTests
{
    [Fact]
    public void Two_copies_of_the_app_both_keep_a_log()
    {
        var folder = Directory.CreateTempSubdirectory("bc-log").FullName;
        try
        {
            using (var first = new FileLoggerProvider(folder))
            using (var second = new FileLoggerProvider(folder))
            {
                first.CreateLogger("A").LogInformation("from the first");
                SpinWait.SpinUntil(() => Directory.GetFiles(folder).Length == 1, 5000);
                second.CreateLogger("B").LogInformation("from the second");
                SpinWait.SpinUntil(() => Directory.GetFiles(folder).Length == 2, 5000);
            }

            var all = string.Concat(Directory.GetFiles(folder).Select(File.ReadAllText));
            Assert.Contains("from the first", all, StringComparison.Ordinal);
            Assert.Contains("from the second", all, StringComparison.Ordinal);
        }
        finally
        {
            Directory.Delete(folder, recursive: true);
        }
    }
}
