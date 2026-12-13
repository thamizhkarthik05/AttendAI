export type Role = "ADMIN" | "FACULTY" | "STUDENT";

export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: Role;
  status: string;
  must_change_password: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}
