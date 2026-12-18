import React, { useEffect, useState } from "react";
import {
  Bookmark,
  Bot,
  Code2,
  Database,
  Loader2,
  MessageSquarePlus,
  Mic,
  MicOff,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { EChart } from "@/components/EChart";
import { api } from "@/lib/api";
import { ChartSpec, ChatMessageItem, ConversationItem, DatasetItem, SavedQueryItem } from "@/types";

const SUGGESTED_QUESTIONS = [
  "What is my total revenue?",
  "Which product generates the highest profit?",
  "Show monthly revenue trends",
  "Which region performs best?",
  "Why did sales decrease?",
  "Predict next month's revenue",
  "Identify underperforming products",
  "Compare 2025 and 2026 sales",
];

interface AssistantPageProps {
  dataset: DatasetItem | null;
  onLoadSample: () => Promise<void>;
}

function buildChartOption(chart: ChartSpec) {
  const xData = chart.data.map((r) => String(r[chart.x_key] ?? ""));
  if (chart.type === "pie") {
    return {
      backgroundColor: "transparent",
      tooltip: { trigger: "item", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
      legend: { bottom: 0, textStyle: { color: "#94A3B8", fontSize: 10 } },
      color: ["#8B5CF6", "#6366F1", "#22D3EE", "#34D399", "#F59E0B", "#F87171"],
      series: [
        {
          type: "pie",
          radius: ["44%", "70%"],
          center: ["50%", "44%"],
          label: { show: false },
          data: chart.data.map((r) => ({ name: String(r[chart.x_key] ?? ""), value: Number(r[chart.y_key] ?? 0) })),
        },
      ],
    };
  }

  if (chart.type === "horizontal_bar") {
    return {
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
      grid: { left: 110, right: 20, top: 18, bottom: 24 },
      xAxis: { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
      yAxis: { type: "category", inverse: true, data: xData, axisLabel: { color: "#F8FAFC", fontSize: 10 } },
      series: [
        {
          name: chart.y_key,
          type: "bar",
          barWidth: 15,
          data: chart.data.map((r) => Number(r[chart.y_key] ?? 0)),
          itemStyle: { color: "#8B5CF6", borderRadius: [0, 6, 6, 0] },
        },
      ],
    };
  }

  const isLine = chart.type === "line" || chart.type === "area";
  return {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#171A26", borderColor: "#292D3D", textStyle: { color: "#F8FAFC" } },
    legend: { data: chart.y_keys, textStyle: { color: "#94A3B8", fontSize: 10 }, top: 0 },
    grid: { left: 52, right: 16, top: 28, bottom: 28 },
    xAxis: { type: "category", data: xData, axisLabel: { color: "#94A3B8", fontSize: 10 } },
    yAxis: { type: "value", splitLine: { lineStyle: { color: "#292D3D", type: "dashed" } }, axisLabel: { color: "#94A3B8", fontSize: 10 } },
    color: ["#8B5CF6", "#22D3EE", "#34D399"],
    series: chart.y_keys.map((yk, idx) => ({
      name: yk,
      type: isLine ? "line" : "bar",
      smooth: isLine,
      areaStyle: chart.type === "area" && idx === 0 ? { color: "rgba(34, 211, 238, 0.25)" } : undefined,
      data: chart.data.map((r) => Number(r[yk] ?? 0)),
    })),
  };
}

export const AssistantPage: React.FC<AssistantPageProps> = ({ dataset, onLoadSample }) => {
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [savedQueries, setSavedQueries] = useState<SavedQueryItem[]>([]);
  const [input, setInput] = useState("");
  const [asking, setAsking] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceNotice, setVoiceNotice] = useState<string | null>(null);
  const [selectedInspectMsg, setSelectedInspectMsg] = useState<ChatMessageItem | null>(null);
  const [datasetDetail, setDatasetDetail] = useState<DatasetItem | null>(null);

  const loadSidebarData = async () => {
    try {
      const [cRes, sqRes] = await Promise.all([api.listConversations(), api.listSavedQueries()]);
      setConversations(cRes.conversations || []);
      setSavedQueries(sqRes.saved_queries || []);
    } catch {
      // ignore initial errors
    }
  };

  useEffect(() => {
    loadSidebarData();
  }, []);

  useEffect(() => {
    if (dataset?.id) {
      api.getDataset(dataset.id).then((res) => setDatasetDetail(res.dataset)).catch(() => {});
    }
  }, [dataset?.id]);

  const openConversation = async (id: string) => {
    setActiveConvId(id);
    const res = await api.getConversation(id);
    const msgs = res.messages || [];
    setMessages(msgs);
    const lastAi = [...msgs].reverse().find((m) => m.role === "assistant");
    setSelectedInspectMsg(lastAi || null);
  };

  const handleSend = async (questionText?: string) => {
    const q = (questionText ?? input).trim();
    if (!q || !dataset || asking) return;
    if (!questionText) setInput("");
    setAsking(true);
    setVoiceNotice(null);

    const tempUser: ChatMessageItem = { id: `tmp-${Date.now()}`, role: "user", content: q };
    setMessages((prev) => [...prev, tempUser]);

    try {
      const res = await api.askAssistant(dataset.id, q, activeConvId);
      setActiveConvId(res.conversation_id);
      setMessages((prev) => [...prev.slice(0, -1), res.user_message, res.assistant_message]);
      setSelectedInspectMsg(res.assistant_message);
      await loadSidebarData();
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { id: `err-${Date.now()}`, role: "assistant", content: `Error: ${err?.message || "Query failed."}` },
      ]);
    } finally {
      setAsking(false);
    }
  };

  const handleVoiceInput = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setVoiceNotice("Speech recognition is not supported by this WebView2 audio profile. Type your question instead.");
      return;
    }
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.interimResults = false;
    setListening(true);
    setVoiceNotice("Listening... speak your business question.");
    rec.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        setInput(transcript);
        setVoiceNotice(`Captured: "${transcript}"`);
      }
      setListening(false);
    };
    rec.onerror = () => {
      setVoiceNotice("Microphone permission unavailable or voice capture timed out.");
      setListening(false);
    };
    rec.onend = () => setListening(false);
    rec.start();
  };

  const handleSaveQuestion = async (msg: ChatMessageItem) => {
    const idx = messages.findIndex((m) => m.id === msg.id);
    const prevUser = idx > 0 ? messages[idx - 1] : null;
    const question = prevUser?.role === "user" ? prevUser.content : msg.content.slice(0, 80);
    await api.saveQuery({
      dataset_id: dataset?.id,
      title: question.slice(0, 60),
      question,
      sql_query: msg.sql_query,
    });
    await loadSidebarData();
  };

  return (
    <div className="h-[calc(100vh-100px)] grid grid-cols-1 lg:grid-cols-12 gap-4 p-4">
      {/* Left: History & Saved Queries */}
      <div className="lg:col-span-3 glass-card rounded-2xl p-3.5 flex flex-col overflow-hidden">
        <button
          onClick={() => {
            setActiveConvId(null);
            setMessages([]);
            setSelectedInspectMsg(null);
          }}
          className="w-full py-2.5 px-3 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold flex items-center justify-center gap-2 shadow-glow"
        >
          <MessageSquarePlus className="w-4 h-4" />
          New Analysis Chat
        </button>

        <div className="mt-4 flex-1 overflow-y-auto space-y-4">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-text-secondary px-1 mb-1.5">
              Conversation History
            </div>
            {conversations.length === 0 ? (
              <p className="text-xs text-text-secondary/70 px-2 py-2">No previous chats yet.</p>
            ) : (
              <div className="space-y-1">
                {conversations.map((c) => (
                  <div
                    key={c.id}
                    className={`group flex items-center justify-between px-2.5 py-2 rounded-xl text-xs cursor-pointer transition-colors ${
                      activeConvId === c.id ? "bg-brand-purple/20 text-white border border-brand-purple/40" : "text-text-secondary hover:bg-bg-secondary/60 hover:text-text-primary"
                    }`}
                  >
                    <span onClick={() => openConversation(c.id)} className="truncate flex-1">
                      {c.title}
                    </span>
                    <button
                      onClick={async () => {
                        await api.deleteConversation(c.id);
                        if (activeConvId === c.id) {
                          setActiveConvId(null);
                          setMessages([]);
                        }
                        loadSidebarData();
                      }}
                      className="opacity-0 group-hover:opacity-100 text-text-secondary hover:text-semantic-danger ml-1"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-text-secondary px-1 mb-1.5">
              Saved Queries
            </div>
            {savedQueries.length === 0 ? (
              <p className="text-xs text-text-secondary/70 px-2 py-1">Bookmark any AI answer to save it here.</p>
            ) : (
              <div className="space-y-1">
                {savedQueries.map((sq) => (
                  <div
                    key={sq.id}
                    className="group flex items-center justify-between px-2.5 py-1.5 rounded-xl bg-bg-primary/50 border border-border-subtle/50 text-xs"
                  >
                    <button
                      onClick={() => handleSend(sq.question)}
                      className="truncate text-left text-text-primary hover:text-brand-cyan flex-1"
                    >
                      {sq.title}
                    </button>
                    <button
                      onClick={async () => {
                        await api.deleteSavedQuery(sq.id);
                        loadSidebarData();
                      }}
                      className="opacity-0 group-hover:opacity-100 text-text-secondary hover:text-semantic-danger ml-1"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Center: Conversational Analytics */}
      <div className="lg:col-span-6 glass-card rounded-2xl flex flex-col overflow-hidden">
        {!dataset ? (
          <div className="flex-1 flex flex-col items-center justify-center p-6 text-center space-y-4">
            <Bot className="w-10 h-10 text-brand-purple" />
            <div className="text-sm font-semibold text-text-primary">Select or load a dataset to start asking questions</div>
            <button
              onClick={onLoadSample}
              className="px-4 py-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold"
            >
              Load 10K Sample Dataset
            </button>
          </div>
        ) : (
          <>
            <div className="flex-1 overflow-y-auto p-4 space-y-4">
              {messages.length === 0 ? (
                <div className="space-y-5 py-6">
                  <div className="text-center space-y-2">
                    <div className="w-11 h-11 mx-auto rounded-2xl bg-brand-purple/20 border border-brand-purple/40 flex items-center justify-center">
                      <Sparkles className="w-5 h-5 text-brand-purple" />
                    </div>
                    <h3 className="font-heading font-semibold text-base text-text-primary">
                      Ask anything about "{dataset.name}"
                    </h3>
                    <p className="text-xs text-text-secondary max-w-md mx-auto">
                      InsightIQ converts your English question into validated read-only DuckDB SQL, executes it against your real records, and charts the results.
                    </p>
                  </div>
                  <div className="flex flex-wrap justify-center gap-2">
                    {SUGGESTED_QUESTIONS.map((sq) => (
                      <button
                        key={sq}
                        onClick={() => handleSend(sq)}
                        className="px-3 py-1.5 rounded-xl bg-bg-primary/80 hover:bg-bg-secondary border border-border-subtle hover:border-brand-purple/50 text-xs text-text-primary transition-colors"
                      >
                        {sq}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
                  >
                    <div
                      onClick={() => msg.role === "assistant" && setSelectedInspectMsg(msg)}
                      className={`max-w-[92%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                        msg.role === "user"
                          ? "bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white"
                          : "bg-bg-primary/85 border border-border-subtle text-text-primary cursor-pointer hover:border-brand-purple/40"
                      }`}
                    >
                      <div className="whitespace-pre-wrap">{msg.content}</div>

                      {msg.error_text && (
                        <div className="mt-2 px-2.5 py-1 rounded-lg bg-bg-secondary/80 text-[11px] text-text-secondary">
                          {msg.error_text}
                        </div>
                      )}

                      {msg.chart && msg.chart.data && msg.chart.data.length > 0 && (
                        <div className="mt-3 p-3 rounded-xl bg-[#10121B] border border-border-subtle/80">
                          <div className="text-[11px] font-semibold text-text-secondary mb-1">{msg.chart.title}</div>
                          <EChart option={buildChartOption(msg.chart)} height={220} />
                        </div>
                      )}

                      {msg.role === "assistant" && msg.sql_query && (
                        <div className="mt-2.5 flex items-center justify-between gap-2 pt-2 border-t border-border-subtle/50">
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedInspectMsg(msg);
                            }}
                            className="text-[11px] text-brand-cyan hover:underline flex items-center gap-1"
                          >
                            <Code2 className="w-3 h-3" />
                            Inspect SQL & Rows ({msg.rows?.length || 0})
                          </button>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              handleSaveQuestion(msg);
                            }}
                            className="text-[11px] text-text-secondary hover:text-brand-purple flex items-center gap-1"
                          >
                            <Bookmark className="w-3 h-3" />
                            Save
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))
              )}

              {asking && (
                <div className="flex items-center gap-2 text-xs text-text-secondary px-2">
                  <Loader2 className="w-4 h-4 animate-spin text-brand-purple" />
                  Generating safe SQL & analyzing dataset...
                </div>
              )}
            </div>

            {/* Composer */}
            <div className="p-3 border-t border-border-subtle bg-bg-primary/50 space-y-2">
              {voiceNotice && <div className="text-[11px] text-brand-cyan px-1">{voiceNotice}</div>}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="flex items-center gap-2"
              >
                <button
                  type="button"
                  onClick={handleVoiceInput}
                  title="Voice Analytics Input"
                  className={`p-2.5 rounded-xl border transition-colors ${
                    listening
                      ? "bg-semantic-danger/20 border-semantic-danger text-semantic-danger animate-pulse"
                      : "bg-bg-card border-border-subtle text-text-secondary hover:text-white"
                  }`}
                >
                  {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                </button>
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask a business question or follow-up (e.g. 'Show regional comparison')..."
                  className="flex-1 px-3.5 py-2.5 rounded-xl bg-bg-card border border-border-subtle text-xs text-text-primary focus:outline-none focus:border-brand-purple"
                />
                <button
                  type="submit"
                  disabled={!input.trim() || asking}
                  className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6366F1] text-white text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Send className="w-3.5 h-3.5" />
                  Ask
                </button>
              </form>
            </div>
          </>
        )}
      </div>

      {/* Right: Query & Dataset Context Inspector */}
      <div className="lg:col-span-3 glass-card rounded-2xl p-4 flex flex-col overflow-hidden space-y-4">
        <div className="flex items-center gap-2 text-xs font-semibold text-text-primary">
          <Database className="w-4 h-4 text-brand-cyan" />
          Query & Dataset Context
        </div>

        {selectedInspectMsg?.sql_query ? (
          <div className="space-y-3 overflow-y-auto flex-1">
            <div>
              <div className="text-[11px] font-semibold text-text-secondary mb-1">Generated Read-Only SQL</div>
              <pre className="p-2.5 rounded-xl bg-[#0B0D14] border border-border-subtle text-[11px] text-brand-cyan overflow-x-auto whitespace-pre-wrap">
                {selectedInspectMsg.sql_query}
              </pre>
            </div>

            {selectedInspectMsg.rows && selectedInspectMsg.rows.length > 0 && (
              <div>
                <div className="text-[11px] font-semibold text-text-secondary mb-1">
                  Query Result Rows ({selectedInspectMsg.rows.length})
                </div>
                <div className="overflow-x-auto rounded-xl border border-border-subtle">
                  <table className="w-full text-[11px] text-left">
                    <thead className="bg-bg-primary text-text-secondary">
                      <tr>
                        {Object.keys(selectedInspectMsg.rows[0]).map((col) => (
                          <th key={col} className="px-2 py-1.5 font-semibold whitespace-nowrap">{col}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle/50">
                      {selectedInspectMsg.rows.slice(0, 12).map((row, idx) => (
                        <tr key={idx}>
                          {Object.keys(selectedInspectMsg.rows![0]).map((col) => (
                            <td key={col} className="px-2 py-1.5 text-text-primary whitespace-nowrap">
                              {String(row[col] ?? "—")}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="flex-1 overflow-y-auto space-y-3">
            <div className="text-[11px] text-text-secondary">
              {datasetDetail
                ? `${datasetDetail.row_count.toLocaleString()} rows • ${datasetDetail.column_count} columns • Quality ${datasetDetail.quality_score}%`
                : "Select a dataset to view schema."}
            </div>
            {datasetDetail?.schema && (
              <div className="space-y-1.5">
                {datasetDetail.schema.map((col) => (
                  <div key={col.name} className="p-2 rounded-xl bg-bg-primary/60 border border-border-subtle/60 flex items-center justify-between text-xs">
                    <span className="font-medium text-text-primary truncate">{col.name}</span>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-bg-secondary text-brand-cyan">
                      {col.semantic_type}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
