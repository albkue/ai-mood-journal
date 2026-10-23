/// API contract models for requests
/// Mirrors backend: schemas.*Create and router-specific request models

/// Mirrors backend: schemas.JournalEntryCreate
class JournalEntryCreate {
  final String title;
  final String content;
  final int? moodRating;

  JournalEntryCreate({this.title = "", required this.content, this.moodRating});

  Map<String, dynamic> toJson() {
    final json = <String, dynamic>{'title': title, 'content': content};
    if (moodRating != null) json['mood_rating'] = moodRating;
    return json;
  }
}

/// Mirrors backend: schemas.JournalEntryUpdate
class JournalEntryUpdate {
  final String? title;
  final String? content;

  JournalEntryUpdate({this.title, this.content});

  Map<String, dynamic> toJson() {
    final json = <String, dynamic>{};
    if (title != null) json['title'] = title;
    if (content != null) json['content'] = content;
    return json;
  }
}

/// Mirrors backend: auth.LoginRequest
class LoginRequest {
  final String username;
  final String password;

  LoginRequest({required this.username, required this.password});

  Map<String, dynamic> toJson() => {'username': username, 'password': password};
}

/// Mirrors backend: schemas.UserCreate
class RegisterRequest {
  final String email;
  final String username;
  final String password;

  RegisterRequest({
    required this.email,
    required this.username,
    required this.password,
  });

  Map<String, dynamic> toJson() => {
    'email': email,
    'username': username,
    'password': password,
  };
}

/// Mirrors backend: auth.RefreshRequest
class RefreshRequest {
  final String refreshToken;

  RefreshRequest({required this.refreshToken});

  Map<String, dynamic> toJson() => {'refresh_token': refreshToken};
}

/// Mirrors backend: auth.DeleteAccountRequest
class DeleteAccountRequest {
  final String password;
  final String confirm; // Must be "DELETE"

  DeleteAccountRequest({required this.password, this.confirm = "DELETE"});

  Map<String, dynamic> toJson() => {'password': password, 'confirm': confirm};
}
