"use server";

import { createSession, deleteSession, verifySession } from '@/lib/auth/session';
import { redirect } from 'next/navigation';
import { cookies } from 'next/headers';

export async function loginAction(password: string) {
  const adminPass = process.env.DEMO_ADMIN_PASSWORD || 'admin';
  const memberPass = process.env.DEMO_MEMBER_PASSWORD || 'member';

  if (password === adminPass) {
    await createSession({
      role: 'admin',
      name: 'Administrator',
      email: 'admin@shakti-ai.gov.in',
    });
    redirect('/dashboard');
  } else if (password === memberPass) {
    await createSession({
      role: 'member',
      name: 'Duty Officer',
      email: 'member@shakti-ai.gov.in',
    });
    redirect('/dashboard');
  } else {
    throw new Error('Invalid credentials');
  }
}

export async function logoutAction() {
  await deleteSession();
  redirect('/login');
}

export async function getSessionAction() {
  const cookieStore = await cookies();
  const sessionCookie = cookieStore.get('shakti_session')?.value;
  if (!sessionCookie) return null;
  
  const payload = await verifySession(sessionCookie);
  return payload;
}
