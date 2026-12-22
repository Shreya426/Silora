import { AuthForm, type Params } from "../auth-form";
export default async function Login({ searchParams }: Params) {
  return <AuthForm register={false} message={(await searchParams).message} />;
}
