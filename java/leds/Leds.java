package leds;

import org.wpilib.driverstation.Alliance;
import org.wpilib.driverstation.MatchState;
import org.wpilib.driverstation.RobotState;
import org.wpilib.math.filter.Debouncer;
import org.wpilib.networktables.NetworkTableInstance;
import org.wpilib.networktables.StringPublisher;
import org.wpilib.system.RobotController;

/**
 * Tells the LED Pi which mode to show. This is an example, so change it to suit your robot.
 *
 * <p>Make one of these in Robot.java, and call update in robotPeriodic.
 */
public class Leds {
  // Set this for your own robot.
  private static final double LOW_BATTERY_VOLTS = 12.0;

  // The voltage goes up and down a little all the time. This says that it is low only after it has
  // been low for 2 seconds while the robot was disabled. So the LEDs don't flash between two modes,
  // and a voltage that was low from driving doesn't show between auto and teleop.
  private final Debouncer lowForLong = new Debouncer(2);

  // The same names are in led_pi/topics.py in the LED Pi's repo.
  private final StringPublisher modePublisher = publish("/LEDs/mode");
  private final StringPublisher alliancePublisher = publish("/LEDs/alliance");
  private final StringPublisher versionPublisher = publish("/LEDs/modeListVersion");

  public Leds() {
    versionPublisher.set(LedMode.version());
  }

  /** Sends the mode and the alliance to the LED Pi. */
  public void update(boolean isAiming, boolean isReady) {
    modePublisher.set(pickMode(isAiming, isReady).name());
    alliancePublisher.set(findAlliance());
  }

  /** Picks the one mode to show. The first one that fits wins, so the order matters. */
  private LedMode pickMode(boolean isAiming, boolean isReady) {
    boolean isDisabled = RobotState.isDisabled();
    boolean isBatteryLow =
        lowForLong.calculate(
            isDisabled && RobotController.getBatteryVoltage() < LOW_BATTERY_VOLTS);

    // Only while the robot is disabled, so it never distracts the drivers in a match.
    if (isBatteryLow) {
      return LedMode.LOW_BATTERY;
    }
    if (isDisabled) {
      return LedMode.DISABLED;
    }
    if (isReady) {
      return LedMode.READY;
    }
    if (isAiming) {
      return LedMode.AIMING;
    }
    if (RobotState.isAutonomous()) {
      return LedMode.AUTO;
    }
    return LedMode.TELEOP;
  }

  /** The robot doesn't know its alliance until the Driver Station has sent it. */
  private static String findAlliance() {
    return MatchState.getAlliance()
        .map(alliance -> alliance == Alliance.RED ? "red" : "blue")
        .orElse("unknown");
  }

  private static StringPublisher publish(String topic) {
    return NetworkTableInstance.getDefault().getStringTopic(topic).publish();
  }
}
