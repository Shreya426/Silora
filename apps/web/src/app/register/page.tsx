import { AuthForm, type Params } from "../auth-form";
export default async function Register({ searchParams }: Params) {
  return <AuthForm register message={(await searchParams).message} />;
}
