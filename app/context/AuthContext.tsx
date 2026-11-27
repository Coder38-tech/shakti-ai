"use client";

import React, { createContext, useContext, useState, useEffect } from 'react';
import { getSessionAction, logoutAction } from '@/app/actions/auth';

type UserRole = 'member' | 'admin' | null;

interface User {
  name: string;
  email: string;
  role: UserRole;
  avatar?: string;
}

interface AuthContextType {
  user: User | null;
  logout: () => void;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function loadSession() {
      try {
        const session = await getSessionAction();
        if (session) {
          setUser({
            name: session.name,
            email: session.email,
            role: session.role,
            avatar: session.role === 'admin' 
              ? "https://ui-avatars.com/api/?name=Admin&background=ef4444&color=fff" 
              : "https://ui-avatars.com/api/?name=Member&background=3b82f6&color=fff"
          });
        }
      } catch (e) {
        console.error("Failed to load session", e);
      } finally {
        setIsLoading(false);
      }
    }
    loadSession();
  }, []);

  const logout = async () => {
    setUser(null);
    await logoutAction();
  };

  return (
    <AuthContext.Provider value={{ user, logout, isLoading }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
