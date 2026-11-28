package pt.novaai.local;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.text.Normalizer;
import java.time.Clock;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Exact tools for standalone local requests. Null delegates the full request to the GGUF. */
public final class LocalExactAnswers {
    private static final Locale PT = Locale.forLanguageTag("pt-PT");
    private static final DateTimeFormatter DATE = DateTimeFormatter.ofPattern(
            "EEEE, d 'de' MMMM 'de' uuuu", PT);
    private static final DateTimeFormatter WEEKDAY = DateTimeFormatter.ofPattern("EEEE", PT);
    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("HH:mm", PT);
    private static final Pattern SPACE = Pattern.compile("[\\p{Z}\\s]+");
    private static final Pattern TIME_QUERY = Pattern.compile(
            "(?:que horas são(?: agora)?|qual é a hora(?: atual| local| de agora)?)");
    private static final Pattern DATE_QUERY = Pattern.compile(
            "(?:que (?:data|dia( da semana)?) (?:é|foi|será|vai ser)|"
            + "qual (?:é|foi|será) (?:a data|o dia( da semana)?)(?: de)?) "
            + "(hoje|ontem|anteontem|amanhã|depois de amanhã|daqui a [0-9]{1,4} dias?|há [0-9]{1,4} dias?)");
    private static final String OPERAND = "([+−-]?[0-9]{1,12}(?:,[0-9]{1,6})?)";
    private static final Pattern NUMBER = Pattern.compile(
            "(?:(quanto é|quanto dá|calcula) )?" + OPERAND
            + "(?: *([+−×*÷/x-]) *| +(mais|menos|vezes|a dividir por|dividido por) +)"
            + OPERAND);

    private LocalExactAnswers() {}

    public static String answer(String request) {
        return answer(request, Clock.systemDefaultZone());
    }

    static String answer(String request, Clock clock) {
        if (request == null || request.length() > 128) return null;
        // The grammar covers isolated requests. Multi-question messages and prose go to the model.
        String text = SPACE.matcher(Normalizer.normalize(request, Normalizer.Form.NFC))
                .replaceAll(" ").trim().toLowerCase(PT);
        if (text.endsWith("?") || text.endsWith(".")) text = text.substring(0, text.length() - 1).trim();

        if (TIME_QUERY.matcher(text).matches()) {
            return "A hora local é " + TIME.format(ZonedDateTime.now(clock)) + ".";
        }
        if (text.equals("qual é a data atual") || text.equals("qual é a data")) return DATE.format(ZonedDateTime.now(clock)) + ".";
        Matcher date = DATE_QUERY.matcher(text);
        if (date.matches()) {
            ZonedDateTime day = ZonedDateTime.now(clock).plusDays(days(date.group(3)));
            return (date.group(1) != null || date.group(2) != null ? WEEKDAY : DATE).format(day) + ".";
        }

        Matcher number = NUMBER.matcher(text);
        if (!number.matches()) return null;
        String operator = number.group(3) == null ? number.group(4) : number.group(3);
        // Compact slash or hyphen notation can be a date, and bare 'x' can give dimensions.
        if (number.group(1) == null && (operator.equals("x")
                || ((operator.equals("/") || operator.equals("-")) && !text.contains(" ")))) return null;
        BigDecimal left = new BigDecimal(number.group(2).replace('−', '-').replace(',', '.'));
        BigDecimal right = new BigDecimal(number.group(5).replace('−', '-').replace(',', '.'));
        switch (operator) {
            case "+": case "mais": return decimal(left.add(right));
            case "-": case "−": case "menos": return decimal(left.subtract(right));
            case "*": case "×": case "x": case "vezes": return decimal(left.multiply(right));
            default: return divide(left, right);
        }
    }

    private static long days(String relative) {
        switch (relative) {
            case "hoje": return 0;
            case "ontem": return -1;
            case "anteontem": return -2;
            case "amanhã": return 1;
            case "depois de amanhã": return 2;
            default:
                String[] parts = relative.split(" ");
                int count = Integer.parseInt(parts[parts.length - 2]);
                return relative.startsWith("há ") ? -count : count;
        }
    }

    private static String decimal(BigDecimal number) {
        return number.stripTrailingZeros().toPlainString().replace('.', ',');
    }

    private static String divide(BigDecimal left, BigDecimal right) {
        if (right.signum() == 0) return "Não é possível dividir por zero.";
        try {
            return decimal(left.divide(right));
        } catch (ArithmeticException repeatingDecimal) {
            int scale = Math.max(left.scale(), right.scale());
            BigInteger numerator = left.setScale(scale).unscaledValue();
            BigInteger denominator = right.setScale(scale).unscaledValue();
            BigInteger gcd = numerator.gcd(denominator);
            return numerator.divide(gcd).multiply(BigInteger.valueOf(denominator.signum()))
                    + "/" + denominator.divide(gcd).abs();
        }
    }
}
