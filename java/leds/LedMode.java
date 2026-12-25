// make_java.py made this file from season/modes.py. Don't change it by hand.
// After the mode list changes, make it again and copy it into the robot code.
package leds;

/** Every mode in the mode list, in alphabetical order. */
public enum LedMode {
  AIMING,
  AUTO,
  DISABLED,
  LOW_BATTERY,
  READY,
  TELEOP;

  /** The version of the mode list. The LED Pi records a warning if its own is different. */
  public static String version() {
    return "b8444fdf";
  }
}
