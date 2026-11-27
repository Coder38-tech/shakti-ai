import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';
import { jwtVerify } from 'jose';

const secretKey = process.env.JWT_SECRET || 'super_secret_prototype_key_32_chars_minimum_here_123';
const encodedKey = new TextEncoder().encode(secretKey);

export async function middleware(request: NextRequest) {
  const sessionCookie = request.cookies.get('shakti_session')?.value;
  const isLoginPage = request.nextUrl.pathname === '/login';

  let payload = null;

  if (sessionCookie) {
    try {
      const verified = await jwtVerify(sessionCookie, encodedKey, {
        algorithms: ['HS256'],
      });
      payload = verified.payload;
    } catch {
      // Invalid or expired token
      payload = null;
    }
  }

  const isAuth = !!payload;

  // Redirect to login if unauthenticated and not on the login page
  if (!isAuth && !isLoginPage) {
    return NextResponse.redirect(new URL('/login', request.url));
  }

  // Redirect to dashboard if authenticated and on the login page
  if (isAuth && isLoginPage) {
    return NextResponse.redirect(new URL('/dashboard', request.url));
  }

  // Handle the root path
  if (request.nextUrl.pathname === '/') {
    return NextResponse.redirect(new URL(isAuth ? '/dashboard' : '/login', request.url));
  }

  // Role-based access control
  if (isAuth && payload) {
    // Restrict settings to admin only
    if (request.nextUrl.pathname.startsWith('/settings')) {
      if (payload.role !== 'admin') {
        return NextResponse.redirect(new URL('/access-denied', request.url));
      }
    }
    
    // Pass role to headers so server components can access it easily if needed
    const requestHeaders = new Headers(request.headers);
    requestHeaders.set('x-user-role', payload.role as string);

    return NextResponse.next({
      request: {
        headers: requestHeaders,
      },
    });
  }

  return NextResponse.next();
}

export const config = {
  matcher: ['/((?!api|_next/static|_next/image|favicon.ico).*)'],
};
