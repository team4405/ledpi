package runner;

import java.util.ArrayList;
import java.util.List;
import java.util.Scanner;
import leds.Leds;

/**
 * Runs the real Leds.java without a robot. The other files here stand in for the few parts of
 * WPILib that it uses, and they read what the robot is doing from this class.
 *
 * <p>Each line it reads is one call of update. It answers with one line: everything that Leds.java
 * sent.
 */
public class RunLeds {
  public static double seconds;
  public static boolean disabled;
  public static boolean autonomous;
  public static double volts;
  public static String alliance;
  public static final List<String> sent = new ArrayList<>();

  public static void main(String[] args) {
    Leds leds = new Leds();
    Scanner lines = new Scanner(System.in);
    while (lines.hasNext()) {
      seconds = Double.parseDouble(lines.next());
      disabled = lines.nextBoolean();
      autonomous = lines.nextBoolean();
      volts = Double.parseDouble(lines.next());
      alliance = lines.next();
      boolean aiming = lines.nextBoolean();
      boolean ready = lines.nextBoolean();
      leds.update(aiming, ready);
      System.out.println(String.join(" ", sent));
      sent.clear();
    }
  }
}
