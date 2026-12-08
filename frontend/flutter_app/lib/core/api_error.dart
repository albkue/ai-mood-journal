import 'dart:convert';
import 'package:http/http.dart' as http;

/// Field-level validation error item from the backend `ErrorOut.errors` array.
class FieldError {
  final String field;
  final String message;

  const FieldError({required this.field, required this.message});

  factory FieldError.fromJson(Map<String, dynamic> json) {
    return FieldError(
      field: (json['field'] ?? '').toString(),
      message: (json['message'] ?? '').toString(),
    );
  }
}

/// Typed representation of the backend error envelope:
/// `{"detail": str, "code": str, "request_id": str?, "errors": [...]}`
class ApiError implements Exception {
  final int statusCode;
  final String code;
  final String detail;
  final String? requestId;
  final List<FieldError> errors;

  const ApiError({
    required this.statusCode,
    required this.code,
    required this.detail,
    this.requestId,
    this.errors = const [],
  });

  factory ApiError.fromResponse(http.Response response) {
    final headerRequestId = response.headers['x-request-id'];
    try {
      final decoded = jsonDecode(response.body);
      if (decoded is Map<String, dynamic>) {
        final rawErrors = decoded['errors'];
        final fieldErrors = rawErrors is List
            ? rawErrors
                .whereType<Map<String, dynamic>>()
                .map(FieldError.fromJson)
                .toList()
            : const <FieldError>[];
        return ApiError(
          statusCode: response.statusCode,
          code: (decoded['code'] ?? 'unknown_error').toString(),
          detail: (decoded['detail'] ?? 'Request failed').toString(),
          requestId: (decoded['request_id'] as String?) ?? headerRequestId,
          errors: fieldErrors,
        );
      }
    } catch (_) {
      // Non-JSON proxy or network error body; fall through to default.
    }
    return ApiError(
      statusCode: response.statusCode,
      code: 'http_${response.statusCode}',
      detail: response.body.isNotEmpty
          ? response.body
          : 'Request failed with status ${response.statusCode}',
      requestId: headerRequestId,
    );
  }

  @override
  String toString() => detail;
}
