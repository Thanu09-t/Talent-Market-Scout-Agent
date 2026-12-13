import { useState, useEffect } from "react";
import { HelpCircle, ArrowRight, Sparkles } from "lucide-react";
import type { ClarificationAnswer, ClarificationQuestion } from "../types/research";

interface ClarificationPanelProps {
  questions: ClarificationQuestion[];
  submitting: boolean;
  onSubmit: (answers: ClarificationAnswer[], proceedWithDefaults: boolean) => void;
}

export function ClarificationPanel({ questions, submitting, onSubmit }: ClarificationPanelProps) {
  const [selected, setSelected] = useState<Record<string, string>>({});

  useEffect(() => {
    const initial: Record<string, string> = {};
    for (const q of questions) {
      if (q.default_answer) {
        initial[q.question_id] = q.default_answer;
      } else if (q.options.length > 0) {
        initial[q.question_id] = q.options[0];
      }
    }
    setSelected(initial);
  }, [questions]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const payload: ClarificationAnswer[] = Object.entries(selected)
      .filter(([, val]) => val.trim().length > 0)
      .map(([question_id, answer]) => ({ question_id, answer: answer.trim() }));
    onSubmit(payload, false);
  };

  return (
    <div className="bg-white border-2 border-blue-200 rounded-lg p-6 shadow-sm">
      <div className="flex items-start gap-3 mb-4">
        <div className="w-9 h-9 rounded-md bg-blue-50 text-accent-600 flex items-center justify-center shrink-0">
          <HelpCircle className="w-5 h-5" />
        </div>
        <div>
          <h3 className="text-base font-semibold text-navy-950">
            Clarification Needed Before Searching
          </h3>
          <p className="text-sm text-slate-600 mt-0.5">
            The Clarification Agent identified missing or ambiguous criteria. Confirm these choices so the Search Planner targets the right postings.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {questions.map((q) => (
          <div key={q.question_id} className="p-4 rounded-md bg-slate-50 border border-slate-200 space-y-2.5">
            <div>
              <div className="text-sm font-medium text-navy-950">{q.question}</div>
              <div className="text-xs text-slate-500 mt-0.5">{q.reason}</div>
            </div>

            {q.options.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {q.options.map((opt) => {
                  const isActive = selected[q.question_id] === opt;
                  return (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setSelected((prev) => ({ ...prev, [q.question_id]: opt }))}
                      className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors ${
                        isActive
                          ? "bg-accent-600 text-white border-accent-600"
                          : "bg-white text-navy-900 border-slate-300 hover:border-accent-500"
                      }`}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>
            )}

            {q.allow_custom && (
              <input
                type="text"
                value={selected[q.question_id] || ""}
                onChange={(e) =>
                  setSelected((prev) => ({ ...prev, [q.question_id]: e.target.value }))
                }
                placeholder="Or enter a custom answer..."
                className="w-full px-3 py-1.5 text-sm bg-white border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-500 focus:border-accent-500"
              />
            )}
          </div>
        ))}

        <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
          <button
            type="button"
            disabled={submitting}
            onClick={() => onSubmit([], true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 disabled:opacity-50"
          >
            <Sparkles className="w-4 h-4 text-slate-500" />
            Use Recommended Defaults
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 px-5 py-2 text-sm font-semibold text-white bg-accent-600 rounded-md hover:bg-accent-500 disabled:opacity-50"
          >
            {submitting ? "Resuming Agent..." : "Submit & Continue Search"}
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </form>
    </div>
  );
}
