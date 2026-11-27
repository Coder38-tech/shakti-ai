"use client";

import { useState, useRef } from 'react';
import { Send, Mic, StopCircle, User, Bot, Loader2, BrainCircuit } from 'lucide-react';
import { apiClient } from '@/lib/api/client';
import { useMode } from '@/app/context/ModeContext';

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  sources?: any[];
  mlOutputs?: any;
}

export default function AIAssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const { mode, replayStormId, replayTime } = useMode();

  const handleSend = async (text: string = input, audioBlob?: Blob) => {
    if (!text.trim() && !audioBlob) return;

    if (text) {
      setMessages(prev => [...prev, { role: 'user', content: text }]);
      setInput('');
    } else {
      setMessages(prev => [...prev, { role: 'user', content: "🎤 [Audio Message]" }]);
    }

    setIsLoading(true);

    try {
      const context = { mode, replayStormId, replayTime };
      let response;

      if (audioBlob) {
        const file = new File([audioBlob], 'recording.webm', { type: 'audio/webm' });
        response = await apiClient.chatVoice(file);
      } else {
        response = await apiClient.chat(text, context);
      }

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: response.answer,
        sources: response.sources,
        mlOutputs: response.ml_outputs
      }]);
    } catch (error) {
      console.error(error);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: "Sorry, I encountered an error processing your request."
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        handleSend("", audioBlob);
      };

      mediaRecorder.start();
      setIsRecording(true);
    } catch (error) {
      console.error("Error accessing microphone", error);
      alert("Could not access microphone.");
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-8rem)] bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
      <div className="p-4 border-b border-slate-200 bg-slate-50 flex items-center">
        <BrainCircuit className="w-6 h-6 text-blue-600 mr-2" />
        <div>
          <h2 className="text-lg font-semibold text-slate-900">SHAKTI AI Assistant</h2>
          <p className="text-sm text-slate-500">Ask questions about cyclone data, ML predictions, or generate advisories.</p>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-center text-slate-500">
            <BrainCircuit className="w-16 h-16 text-slate-200 mb-4" />
            <p className="text-lg font-medium text-slate-700">How can I help you today?</p>
            <p className="text-sm max-w-md mt-2">
              Try asking about the current active cyclone, request a track prediction explanation, or use the microphone to speak your query.
            </p>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`flex max-w-[80%] ${msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}>
              <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${msg.role === 'user' ? 'bg-blue-100 text-blue-600 ml-3' : 'bg-slate-100 text-slate-600 mr-3'
                }`}>
                {msg.role === 'user' ? <User className="w-5 h-5" /> : <Bot className="w-5 h-5" />}
              </div>
              <div className={`p-4 rounded-lg ${msg.role === 'user'
                  ? 'bg-blue-600 text-black rounded-tr-none'
                  : 'bg-slate-50 border border-slate-200 text-slate-800 rounded-tl-none'
                }`}>
                <p className="whitespace-pre-wrap">{msg.content}</p>
                {msg.sources && msg.sources.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-slate-200 text-xs text-slate-500">
                    <strong>Sources:</strong>
                    <ul className="list-disc pl-4 mt-1">
                      {msg.sources.map((s, i) => <li key={i}>{typeof s === 'string' ? s : JSON.stringify(s)}</li>)}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="flex justify-start">
            <div className="flex max-w-[80%] flex-row">
              <div className="flex-shrink-0 w-8 h-8 rounded-full bg-slate-100 text-slate-600 mr-3 flex items-center justify-center">
                <Bot className="w-5 h-5" />
              </div>
              <div className="p-4 rounded-lg bg-slate-50 border border-slate-200 text-slate-800 rounded-tl-none flex items-center">
                <Loader2 className="w-5 h-5 animate-spin text-slate-400 mr-2" />
                <span className="text-slate-500 text-sm">Thinking...</span>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="p-4 bg-slate-50 border-t border-slate-200">
        <div className="flex items-center space-x-2">
          <button
            onClick={isRecording ? stopRecording : startRecording}
            className={`p-3 rounded-full transition-colors ${isRecording ? 'bg-red-100 text-red-600 hover:bg-red-200' : 'bg-slate-200 text-slate-600 hover:bg-slate-300'
              }`}
          >
            {isRecording ? <StopCircle className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            placeholder={isRecording ? "Recording..." : "Type your message..."}
            disabled={isRecording || isLoading}
            className="flex-1 border border-slate-300 rounded-lg px-4 py-2 outline-none focus:border-blue-500 text-black placeholder-black disabled:bg-slate-100 disabled:text-slate-400"
          />

          <button
            onClick={() => handleSend()}
            disabled={!input.trim() || isLoading}
            className="p-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-blue-300 transition-colors"
          >
            <Send className="w-5 h-5" />
          </button>
        </div>
      </div>
    </div>
  );
}
