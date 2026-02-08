import { useState, useRef, useEffect } from "react";
import { useChat } from "@/hooks/use-chat";
import { useTheme } from "@/hooks/use-theme";
import { ChatHeader } from "@/components/ChatHeader";
import { ChatSidebar } from "@/components/ChatSidebar";
import { ChatMessage } from "@/components/ChatMessage";
import { ChatInput } from "@/components/ChatInput";
import { WelcomeScreen } from "@/components/WelcomeScreen";
import { TypingIndicator } from "@/components/TypingIndicator";
import { InstallPrompt } from "@/components/InstallPrompt";

const Index = () => {
    const { theme, toggleTheme } = useTheme();
    const { conversations, active, activeId, isLoading, startNewChat, selectConversation, deleteConversation, sendMessage, setActiveId, } = useChat();
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [active?.messages]);

    const handleSend = (input: string) => {
        sendMessage(input);
    };

    const handleNewChat = () => {
        setActiveId(null);
    };

    const showWelcome = !active || active.messages.length === 0;
    const showTyping = isLoading && active && active.messages[active.messages.length - 1]?.role === "user";

    return (
        <div className="flex h-screen overflow-hidden bg-background">
            <ChatSidebar conversations={conversations} activeId={activeId} onSelect={selectConversation} onDelete={deleteConversation} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
            <div className="flex-1 flex flex-col min-w-0">
                <ChatHeader theme={theme} onToggleTheme={toggleTheme} onToggleSidebar={() => setSidebarOpen(!sidebarOpen)} onNewChat={handleNewChat} />
                {showWelcome ? (
                    <WelcomeScreen onSelectPrompt={handleSend} />
                ) : (
                    <div className="flex-1 overflow-y-auto">
                        <div className="max-w-3xl mx-auto py-6 px-4 space-y-4">
                            {active?.messages.map((msg, i) => (
                                <ChatMessage key={i} message={msg} />
                            ))}
                            {showTyping && <TypingIndicator />}
                            <div ref={messagesEndRef} />
                        </div>
                    </div>
                )}
                <ChatInput onSend={handleSend} isLoading={isLoading} />
            </div>
            <InstallPrompt />
        </div>
    );
};

export default Index;