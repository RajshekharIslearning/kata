import { apiRequest } from "./client";
import type { LoginResponse, User } from "./types";

export async function loginRequest(
  email: string,
  password: string,
): Promise<LoginResponse> {
  return apiRequest<LoginResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
    skipUnauthorizedCallback: true,
  });
}

export async function registerRequest(
  name: string,
  email: string,
  password: string,
): Promise<User> {
  return apiRequest<User>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
    skipUnauthorizedCallback: true,
  });
}
