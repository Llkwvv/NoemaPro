package noema.prep;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Properties;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.security.sasl.AuthenticationException;
import org.apache.hive.service.auth.PasswdAuthenticationProvider;

/** Credentials are local to this data-preparation deployment. */
public final class NoemaPasswordProvider implements PasswdAuthenticationProvider {
    @Override
    public void authenticate(String user, String password) throws AuthenticationException {
        try {
            Properties users = new Properties();
            try (InputStream input = Files.newInputStream(Path.of("/prep-auth/users.properties"))) {
                users.load(input);
            }
            String value = users.getProperty(user);
            if (value == null || password == null) {
                throw new AuthenticationException("Invalid credentials");
            }
            String[] parts = value.split(":");
            PBEKeySpec spec = new PBEKeySpec(password.toCharArray(),
                Base64.getDecoder().decode(parts[0]), 210000, 256);
            byte[] actual;
            try {
                actual = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                    .generateSecret(spec).getEncoded();
            } finally {
                spec.clearPassword();
            }
            if (!MessageDigest.isEqual(actual, Base64.getDecoder().decode(parts[1]))) {
                throw new AuthenticationException("Invalid credentials");
            }
        } catch (AuthenticationException failure) {
            throw failure;
        } catch (Exception failure) {
            // Configuration and provider errors must not disclose credentials.
            throw new AuthenticationException("Authentication unavailable");
        }
    }
}
