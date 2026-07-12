import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Empty,
  EmptyHeader,
  EmptyDescription,
  EmptyTitle,
} from "@/components/ui/empty";
import { Separator } from "@/components/ui/separator";
import { PortalLinkButton } from "@/components/portal-link-button";
import type { UpcomingInvoice } from "@/lib/billing-overview";

const moneyFormatters = new Map<string, Intl.NumberFormat>();

function formatMoney(value: number, currency: string): string {
  let formatter = moneyFormatters.get(currency);
  if (!formatter) {
    formatter = new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
    });
    moneyFormatters.set(currency, formatter);
  }
  return formatter.format(value);
}

function formatDate(date: Date | null): string | null {
  if (!date) {
    return null;
  }
  return date.toLocaleDateString("en-US", {
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

type UpcomingInvoiceCardProps = {
  invoice: UpcomingInvoice | null;
  canManage: boolean;
};

export function UpcomingInvoiceCard({
  invoice,
  canManage,
}: UpcomingInvoiceCardProps) {
  const dueDate = invoice ? formatDate(invoice.periodEnd) : null;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <CardTitle>Upcoming invoice</CardTitle>
          {canManage && <PortalLinkButton label="Invoice history" />}
        </div>
      </CardHeader>
      <CardContent>
        {!invoice || invoice.lines.length === 0 ? (
          <Empty className="border-0 py-8">
            <EmptyHeader>
              <EmptyTitle>No upcoming charges</EmptyTitle>
              <EmptyDescription>
                You have no invoice scheduled. Charges appear here once you have
                an active subscription or on-demand usage.
              </EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : (
          <div className="space-y-4">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Description</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {invoice.lines.map((line) => (
                  <TableRow key={line.id}>
                    <TableCell className="text-foreground">
                      {line.description}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">
                      {formatMoney(line.amountUsd, invoice.currency)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Separator />
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-muted-foreground">
                  Total due{dueDate ? ` on ${dueDate}` : ""}
                </p>
              </div>
              <p className="text-xl font-bold text-foreground tabular-nums">
                {formatMoney(invoice.amountDueUsd, invoice.currency)}
              </p>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
