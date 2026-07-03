import Image from "next/image";
import { ArrowRight } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface FeatureCardProps {
  title: string;
  body: string;
  imageSrc: string;
  imageAlt: string;
  href: string;
  reverse?: boolean;
}

export function FeatureCard({
  title,
  body,
  imageSrc,
  imageAlt,
  href,
  reverse = false,
}: FeatureCardProps) {
  return (
    <Card className="w-full py-0">
      <CardContent className="px-0">
        <div
          className={cn(
            "flex flex-col md:flex-row md:items-stretch",
            reverse ? "md:flex-row-reverse" : "md:flex-row",
          )}
        >
          <div className="flex w-full flex-col justify-center gap-4 p-8 md:w-1/2">
            <h3 className="font-heading text-xl text-foreground">{title}</h3>
            <p className="text-muted-foreground">{body}</p>
            <div>
              <Button asChild variant="outline" className="gap-2">
                <a href={href}>
                  Learn more
                  <ArrowRight />
                </a>
              </Button>
            </div>
          </div>
          <div className={cn("p-4 md:w-1/2", reverse ? "md:pl-0" : "md:pr-0")}>
            <div
              className={cn(
                "relative h-80 w-full overflow-hidden",
                reverse ? "rounded-r-lg" : "rounded-l-lg",
              )}
            >
              <Image
                src={imageSrc}
                alt={imageAlt}
                fill
                sizes="(min-width: 768px) 50vw, 100vw"
                className={cn(
                  "object-cover",
                  reverse ? "object-right" : "object-left",
                )}
              />
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
