import { useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, Loader2 } from 'lucide-react';
import { authApi } from '../../api/auth';
import { useToast } from '../../context/ToastContext';

interface OtpVerifierProps {
  phone: string;
  purpose: 'citizen_register' | 'officer_register' | 'phone_change';
  onVerified: (verificationToken: string, normalizedPhone: string) => void;
  disabled?: boolean;
}

export function OtpVerifier({ phone, purpose, onVerified, disabled }: OtpVerifierProps) {
  const { pushToast } = useToast();
  const [sending, setSending] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [sent, setSent] = useState(false);
  const [verified, setVerified] = useState(false);
  const [otp, setOtp] = useState('');
  const [countdown, setCountdown] = useState(0);
  const [error, setError] = useState('');

  useEffect(() => {
    setSent(false);
    setVerified(false);
    setOtp('');
    setCountdown(0);
    setError('');
  }, [phone]);

  useEffect(() => {
    if (countdown <= 0) return;
    const t = window.setInterval(() => setCountdown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearInterval(t);
  }, [countdown]);

  const handleSend = async () => {
    setError('');
    setSending(true);
    try {
      const res = await authApi.sendOtp(phone, purpose);
      setSent(true);
      setCountdown(res.expiresInSeconds);
      if (res.devOtp) {
        pushToast({
          title: 'Simulated SMS OTP (Prototype)',
          message: `Your 6-digit verification code for ${res.phone} is ${res.devOtp}`,
          variant: 'info',
          durationMs: 15000,
        });
      } else {
        pushToast({
          title: 'OTP Sent',
          message: `A 6-digit verification code was sent to ${res.phone}.`,
          variant: 'success',
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to send OTP.');
    } finally {
      setSending(false);
    }
  };

  const handleVerify = async () => {
    setError('');
    if (!/^\d{6}$/.test(otp)) {
      setError('Enter the 6-digit numeric OTP.');
      return;
    }
    setVerifying(true);
    try {
      const res = await authApi.verifyOtp(phone, otp, purpose);
      setVerified(true);
      onVerified(res.verificationToken, res.phone);
      pushToast({ title: 'Phone Verified', message: `${res.phone} verified successfully.`, variant: 'success' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid OTP.');
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
          {verified ? (
            <>
              <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
              <span className="text-emerald-700">Mobile number verified</span>
            </>
          ) : (
            <>
              <KeyRound className="h-4 w-4 text-civic-500" aria-hidden="true" />
              <span>6-Digit OTP Verification</span>
            </>
          )}
        </div>
        {!verified && (
          <button
            type="button"
            disabled={disabled || sending || phone.replace(/\D/g, '').length < 10}
            onClick={handleSend}
            className="inline-flex items-center gap-1.5 rounded-lg bg-civic-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-civic-600 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {sending && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
            {sent ? 'Resend OTP' : 'Send OTP'}
          </button>
        )}
      </div>

      {sent && !verified && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <input
            type="text"
            inputMode="numeric"
            maxLength={6}
            value={otp}
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
            placeholder="Enter 6-digit OTP"
            aria-label="Enter 6-digit OTP"
            className="w-40 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold tracking-widest tabular-nums focus:border-civic-500 focus:outline-none focus:ring-2 focus:ring-civic-500/20"
          />
          <button
            type="button"
            disabled={verifying || otp.length !== 6}
            onClick={handleVerify}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {verifying && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
            Verify Code
          </button>
          {countdown > 0 && (
            <span className="text-xs text-slate-500 tabular-nums">
              Expires in {Math.floor(countdown / 60)}:{String(countdown % 60).padStart(2, '0')}
            </span>
          )}
        </div>
      )}

      {error && <p className="mt-2 text-xs font-medium text-red-600">{error}</p>}
    </div>
  );
}
