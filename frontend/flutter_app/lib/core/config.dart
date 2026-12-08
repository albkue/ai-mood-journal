/// Runtime app configuration supplied at build time via `--dart-define`.
///
/// Example:
///   flutter build apk --dart-define=API_BASE_URL=https://api.example.com/api/v1
class AppConfig {
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1',
  );
}
