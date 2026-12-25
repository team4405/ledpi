package org.wpilib.driverstation;

import java.util.Optional;
import runner.RunLeds;

public class MatchState {
  public static Optional<Alliance> getAlliance() {
    if (RunLeds.alliance.equals("none")) {
      return Optional.empty();
    }
    return Optional.of(Alliance.valueOf(RunLeds.alliance));
  }
}
