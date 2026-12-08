import 'package:flutter/material.dart';
import '../models/user.dart';
import '../services/auth_service.dart';

class AuthProvider extends ChangeNotifier {
  final Future<String> Function(String username, String password) _loginFn;
  final Future<User> Function(String email, String username, String password)
      _registerFn;
  final Future<void> Function() _logoutFn;
  final Future<String?> Function() _getTokenFn;

  User? _user;
  String? _token;
  bool _isLoading = false;
  bool _isInitializing = true;
  String? _error;

  AuthProvider({
    Future<String> Function(String username, String password)? loginFn,
    Future<User> Function(String email, String username, String password)?
        registerFn,
    Future<void> Function()? logoutFn,
    Future<String?> Function()? getTokenFn,
    String? initialToken,
    bool initialInitializing = true,
  })  : _loginFn = loginFn ?? AuthService.login,
        _registerFn = registerFn ?? AuthService.register,
        _logoutFn = logoutFn ?? AuthService.logout,
        _getTokenFn = getTokenFn ?? AuthService.getToken,
        _token = initialToken,
        _isInitializing = initialInitializing;

  User? get user => _user;
  String? get token => _token;
  bool get isLoading => _isLoading;
  bool get isInitializing => _isInitializing;
  String? get error => _error;
  bool get isAuthenticated => _token != null;

  void clearError() {
    if (_error != null) {
      _error = null;
      notifyListeners();
    }
  }

  Future<bool> login(String username, String password) async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      _token = await _loginFn(username.trim(), password);
      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _error = e.toString().replaceFirst('Exception: ', '');
      _isLoading = false;
      notifyListeners();
      return false;
    }
  }

  Future<bool> register(String email, String username, String password) async {
    _isLoading = true;
    _error = null;
    notifyListeners();

    try {
      _user = await _registerFn(email.trim(), username.trim(), password);
      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _error = e.toString().replaceFirst('Exception: ', '');
      _isLoading = false;
      notifyListeners();
      return false;
    }
  }

  Future<void> logout() async {
    await _logoutFn();
    _user = null;
    _token = null;
    _error = null;
    notifyListeners();
  }

  Future<void> checkAuth() async {
    try {
      _token = await _getTokenFn();
    } catch (_) {
      _token = null;
    } finally {
      _isInitializing = false;
      notifyListeners();
    }
  }
}
