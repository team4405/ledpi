package org.wpilib.driverstation;

import runner.RunLeds;

public class RobotState {
  public static boolean isDisabled() {
    return RunLeds.disabled;
  }

  public static boolean isAutonomous() {
    return RunLeds.autonomous;
  }
}
