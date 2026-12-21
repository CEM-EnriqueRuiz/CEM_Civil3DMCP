using Civil3DMcpPlugin;
using Xunit;

namespace Civil3dMcpPlugin.Tests;

/// <summary>
/// What pressing CEM_Civil3DMCP does, over a Civil 3D of its own: the three cases, a dialog closed without choosing, and a
/// failure at each step; and C3DMCPSIGNIN, which shares its protection. The ribbon, the dialogs and the sign-in window are
/// never opened here.
/// </summary>
public class ButtonPressTests
{
  /// <summary>A Civil 3D whose steps are written down; a step named in <see cref="Fails"/> throws instead.</summary>
  private sealed class FakeCivil3D : IButtonHost
  {
    public readonly List<string> Steps = [];
    public readonly List<string> Said = [];
    public readonly List<string> Noticed = [];
    public readonly List<string> Logged = [];
    public string[] Fails = [];
    public bool PortTaken;
    public ButtonChoice Choice;
    public SignInResult Result = new(SignInEnd.Connected, "connected");
    public Action WhileAsking = () => { };

    public bool Connected { get; set; }
    public bool SocketOpen { get; set; }

    public string OpenSocket()
    {
      Step("open");
      SocketOpen = !PortTaken;
      return PortTaken ? "port taken" : "listening";
    }

    public void CloseSocket() { Step("close socket"); SocketOpen = false; }

    public void CloseAll() { Step("close all"); Connected = SocketOpen = false; }

    public SignInResult SignIn(bool withSavedSession)
    {
      Step(withSavedSession ? "sign in, saved first" : "sign in, window");
      WhileAsking();
      Connected = Result.End == SignInEnd.Connected;
      return Result;
    }

    public ButtonChoice Choose() { Step("choose"); WhileAsking(); return Choice; }

    public void Say(string message) { if (Fails.Contains("say")) throw new InvalidOperationException("say broke"); Said.Add(message); }

    public void Notice(string message) { if (Fails.Contains("notice")) throw new InvalidOperationException("notice broke"); Noticed.Add(message); }

    public void Log(string line) => Logged.Add(line);

    private void Step(string name)
    {
      Steps.Add(name);
      if (Fails.Contains(name)) throw new InvalidOperationException($"{name} broke");
    }
  }

  private static FakeCivil3D Press(FakeCivil3D civil3D)
  {
    new ButtonPress(civil3D).Run();
    return civil3D;
  }

  /// <summary>
  /// A second press while one is asking, made only once: its mark is set before it presses. Without the protection, a
  /// press that pressed again each time would call itself until the process died, and the test would never fail by name.
  /// </summary>
  private static Action Once(Action press)
  {
    var pressed = false;
    return () =>
    {
      if (pressed) return;
      pressed = true;
      press();
    };
  }

  [Fact]
  public void With_nothing_open_it_opens_the_port_and_signs_in_with_the_saved_session_first()
  {
    var civil3D = Press(new FakeCivil3D());
    Assert.Equal(["open", "sign in, saved first"], civil3D.Steps);
    Assert.Equal(["connected"], civil3D.Said);
    Assert.True(civil3D.SocketOpen && civil3D.Connected);
  }

  [Theory]
  [InlineData(SignInEnd.ReadOnly)]
  [InlineData(SignInEnd.Unreachable)]
  public void Without_the_service_the_port_stays_open_and_it_is_said(SignInEnd end)
  {
    var civil3D = Press(new FakeCivil3D { Result = new(end, "read-only") });
    Assert.Equal(["read-only"], civil3D.Said);
    Assert.True(civil3D.SocketOpen);
  }

  [Fact]
  public void Cancelling_the_sign_in_leaves_everything_as_it_was_and_says_nothing()
  {
    var closed = Press(new FakeCivil3D { Result = new(SignInEnd.Cancelled, "not said") });
    Assert.Equal(["open", "sign in, saved first", "close socket"], closed.Steps);
    Assert.Empty(closed.Said);

    var open = Press(new FakeCivil3D { SocketOpen = true, Choice = ButtonChoice.SignIn, Result = new(SignInEnd.Cancelled, "not said") });
    Assert.Equal(["choose", "sign in, window"], open.Steps);
    Assert.True(open.SocketOpen);
    Assert.Empty(open.Said);
  }

  [Fact]
  public void A_session_that_cannot_be_saved_closes_the_port_this_press_opened_and_says_why()
  {
    var civil3D = Press(new FakeCivil3D { Result = new(SignInEnd.NotSaved, "the file is in use") });
    Assert.Equal(["open", "sign in, saved first", "close socket"], civil3D.Steps);
    Assert.Equal(["the file is in use"], civil3D.Said);
  }

  [Fact]
  public void A_port_another_civil_3d_has_is_said_and_is_never_closed_from_here()
  {
    var joined = Press(new FakeCivil3D { PortTaken = true });
    Assert.Equal(["connected\n\nport taken"], joined.Said);

    var cancelled = Press(new FakeCivil3D { PortTaken = true, Result = new(SignInEnd.Cancelled, "not said") });
    Assert.Equal(["open", "sign in, saved first"], cancelled.Steps);
  }

  [Fact]
  public void A_civil_3d_nobody_reaches_is_never_said_to_be_read_only()
  {
    Assert.Equal("Sin conexión con el servicio Civil3DMCP: solo lectura, desde este equipo.", SignInResult.WithoutService(socketOpen: true));
    var second = Press(new FakeCivil3D { PortTaken = true, Result = new(SignInEnd.ReadOnly, SignInResult.WithoutService(socketOpen: false)) });
    Assert.Equal(["Este Civil 3D no está conectado, ni con el servicio Civil3DMCP ni por el puerto local.\n\nport taken"], second.Said);
  }

  [Fact]
  public void With_the_port_open_and_no_service_it_asks_and_sign_in_opens_the_window()
  {
    var civil3D = Press(new FakeCivil3D { SocketOpen = true, Choice = ButtonChoice.SignIn });
    Assert.Equal(["choose", "sign in, window"], civil3D.Steps);
    Assert.Equal(["connected"], civil3D.Said);
  }

  [Fact]
  public void With_the_port_open_and_no_service_close_closes_and_says_so()
  {
    var civil3D = Press(new FakeCivil3D { SocketOpen = true, Choice = ButtonChoice.Close });
    Assert.Equal(["choose", "close all"], civil3D.Steps);
    Assert.Equal([ButtonPress.Closed], civil3D.Said);
  }

  [Fact]
  public void Closing_the_dialog_without_choosing_changes_nothing()
  {
    var civil3D = Press(new FakeCivil3D { SocketOpen = true, Choice = ButtonChoice.Dismissed });
    Assert.Equal(["choose"], civil3D.Steps);
    Assert.Empty(civil3D.Said);
    Assert.True(civil3D.SocketOpen);
  }

  [Theory]
  [InlineData(true)]
  [InlineData(false)] // a second Civil 3D: the port is the first one's
  public void Connected_it_closes_the_link_and_the_port_and_says_so(bool socketOpen)
  {
    var civil3D = Press(new FakeCivil3D { Connected = true, SocketOpen = socketOpen });
    Assert.Equal(["close all"], civil3D.Steps);
    Assert.Equal([ButtonPress.Closed], civil3D.Said);
  }

  public static TheoryData<string, bool, bool, ButtonChoice> FailingSteps => new()
  {
    { "open", false, false, ButtonChoice.Dismissed },
    { "sign in, saved first", false, false, ButtonChoice.Dismissed },
    { "choose", false, true, ButtonChoice.Dismissed },
    { "sign in, window", false, true, ButtonChoice.SignIn },
    { "close all", false, true, ButtonChoice.Close },
    { "close all", true, true, ButtonChoice.Dismissed },
  };

  [Theory]
  [MemberData(nameof(FailingSteps))]
  public void A_step_that_fails_is_logged_and_said_and_the_next_press_works(string step, bool connected, bool socketOpen, ButtonChoice choice)
  {
    var civil3D = new FakeCivil3D { Fails = [step], Connected = connected, SocketOpen = socketOpen, Choice = choice };
    var button = new ButtonPress(civil3D);
    button.Run();
    Assert.Equal($"CEM_Civil3DMCP ha fallado: {step} broke", Assert.Single(civil3D.Said));
    Assert.Contains($"{step} broke", Assert.Single(civil3D.Logged));

    civil3D.Fails = [];
    var before = civil3D.Steps.Count;
    button.Run();
    Assert.True(civil3D.Steps.Count > before);
    Assert.Single(civil3D.Logged);
  }

  [Fact]
  public void Closing_the_port_after_a_cancel_can_fail_too()
  {
    var civil3D = Press(new FakeCivil3D { Fails = ["close socket"], Result = new(SignInEnd.Cancelled, "not said") });
    Assert.Contains("close socket broke", Assert.Single(civil3D.Said));
  }

  [Fact]
  public void A_dialog_that_cannot_be_shown_leaves_its_words_on_the_command_line()
  {
    var civil3D = Press(new FakeCivil3D { Fails = ["say"] });
    Assert.Equal(["connected"], civil3D.Noticed);
    Assert.Contains("say broke", Assert.Single(civil3D.Logged));
  }

  [Fact]
  public void Nothing_is_thrown_even_when_nothing_can_be_said()
  {
    var civil3D = Press(new FakeCivil3D { Fails = ["open", "say", "notice"] });
    Assert.Equal(3, civil3D.Logged.Count);
  }

  [Theory]
  [InlineData(false)]
  [InlineData(true)]
  public void A_press_while_one_is_asking_does_nothing(bool socketOpen)
  {
    var civil3D = new FakeCivil3D { SocketOpen = socketOpen };
    var button = new ButtonPress(civil3D);
    civil3D.WhileAsking = Once(button.Run); // a floating ribbon stays enabled under the dialog
    button.Run();
    Assert.Equal(socketOpen ? 1 : 2, civil3D.Steps.Count);
  }

  [Fact]
  public void The_command_signs_in_with_the_saved_session_first_and_answers_on_the_command_line()
  {
    var civil3D = new FakeCivil3D { SocketOpen = true };
    new ButtonPress(civil3D).SignIn();
    Assert.Equal(["sign in, saved first"], civil3D.Steps);
    Assert.Equal(["connected"], civil3D.Noticed);
    Assert.Empty(civil3D.Said);
  }

  [Fact]
  public void The_button_does_nothing_while_the_command_is_asking_nor_the_command_while_the_button_is()
  {
    var command = new FakeCivil3D { SocketOpen = true };
    var button = new ButtonPress(command);
    command.WhileAsking = Once(button.Run);
    button.SignIn();
    Assert.Equal(["sign in, saved first"], command.Steps);

    var pressed = new FakeCivil3D { SocketOpen = true };
    button = new ButtonPress(pressed);
    pressed.WhileAsking = Once(button.SignIn);
    button.Run();
    Assert.Equal(["choose"], pressed.Steps);
    Assert.Empty(pressed.Noticed);
  }

  [Fact]
  public void A_command_that_fails_is_logged_and_said_and_the_button_works_after_it()
  {
    var civil3D = new FakeCivil3D { Fails = ["sign in, saved first"] };
    var button = new ButtonPress(civil3D);
    button.SignIn();
    Assert.Equal("CEM_Civil3DMCP ha fallado: sign in, saved first broke", Assert.Single(civil3D.Noticed));
    Assert.Single(civil3D.Logged);

    civil3D.Fails = [];
    button.Run();
    Assert.Equal(["connected"], civil3D.Said);
  }
}
