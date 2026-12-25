package org.wpilib.system;

import runner.RunLeds;

public class RobotController {
  public static double getBatteryVoltage() {
    return RunLeds.volts;
  }
}
