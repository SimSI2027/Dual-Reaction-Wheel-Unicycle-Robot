using BalanceControl.App.Services;
using BalanceControl.App.ViewModels;
using BalanceControl.Core.Journal;
using BalanceControl.Core.Link;
using BalanceControl.Core.Safety;
using BalanceControl.Core.Telemetry;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Time.Testing;

namespace BalanceControl.App.Tests;

/// <summary>The day's sentence is typed once a day (F8). A rehearsal with the simulated robot approves nothing for the real one.</summary>
public sealed class FlightApprovalStoreTests : IDisposable
{
    private const string Sentence = "I approve the flight day for 2026-12-24";
    private readonly string _file = Path.Combine(Path.GetTempPath(), "BalanceControl.App.Tests", Guid.NewGuid().ToString("N"), "flight-approval.txt");

    private sealed class NoSleep : IKeepAwake
    {
        public void Set(bool keepAwake)
        {
        }
    }

    public void Dispose()
    {
        if (Directory.Exists(Path.GetDirectoryName(_file)))
        {
            Directory.Delete(Path.GetDirectoryName(_file)!, recursive: true);
        }
    }

    private (SafetyController Safety, FlightApprovalStore Store, AppTransportProvider Transports) Start(bool demo, int day = 24)
    {
        var time = new FakeTimeProvider(new DateTimeOffset(2026, 12, day, 12, 0, 0, TimeSpan.Zero));
        var telemetry = new TelemetryMonitor(time);
        var journal = new EventJournal(time);
        var transports = new AppTransportProvider(time, NullLoggerFactory.Instance) { DemoMode = demo };
        var safety = new SafetyController(new ConnectionManager(transports, telemetry, journal, time), telemetry, journal, new NoSleep(), time);
        var store = new FlightApprovalStore(safety, transports, _file);
        store.Reload();
        return (safety, store, transports);
    }

    private static bool Approved(SafetyController safety) => safety.IsPatternApproved(TestPattern.FlightDay[0]);

    [Fact]
    public void Typed_once_it_holds_after_a_restart_until_the_day_is_over()
    {
        var (safety, store, _) = Start(demo: false);
        Assert.False(Approved(safety));
        Assert.True(safety.ApprovePattern(TestPattern.FlightDay[0], Sentence).Success);
        store.Keep(Sentence);
        Assert.True(Approved(Start(demo: false).Safety));
        Assert.False(Approved(Start(demo: false, day: 25).Safety));
    }

    [Fact]
    public void A_rehearsal_approves_nothing_for_the_real_robot()
    {
        var (safety, store, transports) = Start(demo: true);
        Assert.True(safety.ApprovePattern(TestPattern.FlightDay[0], Sentence).Success);
        store.Keep(Sentence);
        Assert.False(File.Exists(_file)); // not after a restart
        transports.DemoMode = false;
        store.Reload();
        Assert.False(Approved(safety)); // and not in the same app once it is switched to the real one
    }

    [Fact]
    public void A_flight_goes_on_from_the_chosen_run()
    {
        Assert.Equal(TestPattern.FlightDay, TestPattern.FlightFrom(TestPattern.FlightDay[0].Name).List);
        Assert.Equal(TestPattern.Flight14Day.Skip(1), TestPattern.FlightFrom(TestPattern.Flight14Day[1].Name).List);
        Assert.Equal(TestPattern.Flight14MapDay, TestPattern.FlightDay); // F32: flight 14 is one run, one start
        Assert.All(TestPattern.FlightFrom(TestPattern.FlightDay[0].Name).Again, p => Assert.Same(TestPattern.Flight14Map, p)); // the same run again until the battery is low
        Assert.All(TestPattern.FlightFrom(TestPattern.Flight14Day[0].Name).Again, p => Assert.Same(TestPattern.Flight14Ride, p)); // F30's three runs are still flown from their names
        Assert.Equal(TestPattern.Flight12Day, TestPattern.FlightFrom(TestPattern.Flight12Day[0].Name).List); // flight 12's runs are still flown from their names
        Assert.Equal(TestPattern.Flight11Day, TestPattern.FlightFrom(TestPattern.Flight11Day[0].Name).List); // flight 11's stay, with their free ride after them
        Assert.All(TestPattern.FlightFrom(TestPattern.Flight11Day[0].Name).Again, p => Assert.Same(TestPattern.Flight11FreeRide, p));
        var nine = TestPattern.FlightFrom(TestPattern.Flight9Day[1].Name); // flight 9's eight stay
        Assert.Equal(TestPattern.Flight9Day.Skip(1), nine.List);
        Assert.All(nine.Again.Select((p, i) => (p, i)), x => Assert.Equal(TestPattern.Flight9Wild[x.i % 5], x.p));
        var more = TestPattern.FlightFrom(TestPattern.Flight8Day[0].Name).Again; // flight 8: the owner's order of the day: the lab once more, then the wild ones, round after round
        Assert.Equal(TestPattern.Flight8LabSets, more[0]);
        Assert.All(more.Skip(1).Select((p, i) => (p, i)), x => Assert.Equal(TestPattern.Flight8Wild[x.i % 4], x.p));
        Assert.Equal([TestPattern.Flight8Circles, TestPattern.Flight8Eight, TestPattern.Flight8TenSpins, TestPattern.Flight8Sprint], TestPattern.Flight8Wild);
        var seven = TestPattern.FlightFrom(TestPattern.Flight7Day[1].Name); // flight 7's stay
        Assert.Equal(TestPattern.Flight7Day.Skip(1), seven.List);
        var again = seven.Again; // flight 7: the shows, round after round, until the battery no longer arms
        Assert.All(again.Select((p, i) => (p, i)), x => Assert.Equal(TestPattern.Shows[x.i % 3], x.p));
        Assert.True(again.Count >= 30);
        var show = TestPattern.FlightFrom(TestPattern.ShowEight.Name); // one click, one show
        Assert.Equal([TestPattern.ShowEight], show.List);
        Assert.Empty(show.Again);
        var six = TestPattern.FlightFrom(TestPattern.Flight6Day[1].Name); // flight 6's four stay
        Assert.Equal(TestPattern.Flight6Day.Skip(1), six.List);
        Assert.Empty(six.Again);
        var five = TestPattern.FlightFrom(TestPattern.Flight5Day[1].Name); // flight 5's four stay
        Assert.Equal(TestPattern.Flight5Day.Skip(1), five.List);
        Assert.Equal([TestPattern.Flight5OutAndBack], five.Again); // run 3 once more, above 23.8 V
        var four = TestPattern.FlightFrom("Flight 4: out and back, fast"); // flight 4's five stay
        Assert.Equal(TestPattern.Flight4Day.Skip(2), four.List);
        Assert.Equal(TestPattern.Flight4DayAgain, four.Again);
        Assert.Equal([TestPattern.Flight3BriskAfterDrives, TestPattern.Flight3BriskAfterDrives], TestPattern.FlightFrom("Flight 3: brisk after drives").List); // twice
        Assert.Equal(12, TestPattern.Flight3BriskAfterDrives.Steps.Count(s => s is { Action: PatternAction.Turn, Amount: 900 }));
        Assert.Equal(TestPattern.FlightDay, TestPattern.FlightFrom("Flight: turns").List); // a pattern of another day: the whole list
    }
}
