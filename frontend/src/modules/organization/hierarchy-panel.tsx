"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, ChevronDown, ChevronRight, GitFork, MapPin, User } from "lucide-react";
import { organizationService } from "@/services/organization.service";
import type {
  DepartmentTreeNode,
  OrganizationHierarchy,
  ReportingTreeNode,
} from "@/types/employee";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

function DeptBranch({ node, depth = 0 }: { node: DepartmentTreeNode; depth?: number }) {
  const [open, setOpen] = useState(true);
  const hasChildren = node.children.length > 0;
  return (
    <div style={{ marginLeft: depth * 18 }} className="space-y-1.5">
      <div className="flex items-center justify-between rounded-md border bg-card px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          {hasChildren ? (
            <button type="button" onClick={() => setOpen((v) => !v)} className="text-muted-foreground">
              {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            </button>
          ) : (
            <span className="w-3.5" />
          )}
          <Building2 className="h-3.5 w-3.5 text-primary" />
          <span className="font-medium">{node.name}</span>
          <span className="font-mono text-[11px] text-muted-foreground">({node.code})</span>
        </div>
        <Badge variant="secondary">{node.headcount} emp</Badge>
      </div>
      {open && hasChildren && node.children.map((ch) => <DeptBranch key={ch.id} node={ch} depth={depth + 1} />)}
    </div>
  );
}

function ReportingBranch({ node, depth = 0 }: { node: ReportingTreeNode; depth?: number }) {
  const [open, setOpen] = useState(true);
  const hasChildren = node.children.length > 0;
  return (
    <div style={{ marginLeft: depth * 20 }} className="space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-card px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          {hasChildren ? (
            <button type="button" onClick={() => setOpen((v) => !v)} className="text-muted-foreground">
              {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            </button>
          ) : (
            <span className="w-3.5" />
          )}
          <User className="h-3.5 w-3.5 text-primary" />
          <Link href={`/employees/${node.id}`} className="font-semibold text-primary hover:underline">
            {node.full_name}
          </Link>
          <span className="font-mono text-[11px] text-muted-foreground">{node.employee_id_number}</span>
          <span className="text-muted-foreground">· {node.designation || "Member"}</span>
        </div>
        <div className="flex items-center gap-1.5">
          {node.department && <Badge variant="outline">{node.department}</Badge>}
          {node.location && (
            <span className="text-[11px] text-muted-foreground flex items-center gap-1">
              <MapPin className="h-3 w-3" /> {node.location}
            </span>
          )}
        </div>
      </div>
      {open &&
        hasChildren &&
        node.children.map((ch) => <ReportingBranch key={ch.id} node={ch} depth={depth + 1} />)}
    </div>
  );
}

export function HierarchyPanel({ orgId }: { orgId: string }) {
  const [hierarchy, setHierarchy] = useState<OrganizationHierarchy | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    organizationService
      .getHierarchy(orgId)
      .then(setHierarchy)
      .catch(() => setHierarchy(null))
      .finally(() => setLoading(false));
  }, [orgId]);

  if (loading) {
    return <div className="text-xs text-muted-foreground py-6">Loading organization hierarchy...</div>;
  }

  if (!hierarchy) {
    return <div className="text-xs text-muted-foreground py-6">Unable to load hierarchy.</div>;
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <Card className="lg:col-span-5">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-primary" />
            Corporate Department Tree
          </CardTitle>
          <CardDescription>
            {hierarchy.legal_entities.length} legal entities · {hierarchy.locations.length} active branches
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {hierarchy.department_tree.length === 0 ? (
            <div className="text-xs text-muted-foreground">No departments configured.</div>
          ) : (
            hierarchy.department_tree.map((node) => <DeptBranch key={node.id} node={node} />)
          )}
        </CardContent>
      </Card>

      <Card className="lg:col-span-7">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <GitFork className="h-4 w-4 text-primary" />
            Employee Reporting Org Chart
          </CardTitle>
          <CardDescription>
            Primary manager-to-direct-report hierarchy governing ABAC data access.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {hierarchy.reporting_tree.length === 0 ? (
            <div className="text-xs text-muted-foreground">No employees onboarded yet.</div>
          ) : (
            hierarchy.reporting_tree.map((node) => <ReportingBranch key={node.id} node={node} />)
          )}
        </CardContent>
      </Card>
    </div>
  );
}
